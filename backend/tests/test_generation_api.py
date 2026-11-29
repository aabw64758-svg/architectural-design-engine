from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
import json

import pytest

from app.api import generation
from test_accounts_projects import PROJECTS, bearer, login, register


FIXTURES = Path(__file__).parent / "fixtures"


def test_optimization_api_persists_snapshots_and_enforces_owner_scope(api, monkeypatch):
    for username in ("generation.owner", "generation.stranger"):
        assert register(api, username).status_code == 201
    owner = bearer(login(api, "generation.owner"))
    stranger = bearer(login(api, "generation.stranger"))
    requirements = json.loads((FIXTURES / "residential_villa.json").read_text())
    requirements["budget"]["amount"] = "1"
    created = api.post(PROJECTS, headers=owner, json={"name": "فيلا اختبار", "requirements": requirements})
    assert created.status_code == 201
    project = f'{PROJECTS}/{created.json()["id"]}'
    payload = {
        "expected_version": 1,
        "geometry": {"seed": 187, "requested": 5},
        "optimization": {"population_size": 8, "generations": 3},
        "assessment": json.loads((FIXTURES / "experimental_residential_assessment.json").read_text()),
    }
    assert api.post(f"{project}/generate", headers=stranger, json=payload).status_code == 404
    assert api.post(f"{project}/generate", headers=owner, json={**payload, "expected_version": 2}).status_code == 409
    invalid = api.post(f"{project}/generate", headers=owner, json={**payload, "assessment": {}})
    assert invalid.status_code == 422
    assert invalid.json()["errors"][0]["code"] == "requirements_cost_rate_currency"

    worker = api.app.state.generation_worker
    invoke = worker.run
    entered = Event()
    proceed = Event()

    def run_when_ready(*args):
        entered.set()
        if not proceed.wait(timeout=10):
            raise RuntimeError("API test did not release the worker")
        return invoke(*args)

    monkeypatch.setattr(worker, "run", run_when_ready)
    with ThreadPoolExecutor(max_workers=1) as pool:
        generating = pool.submit(api.post, f"{project}/generate", headers=owner, json=payload)
        try:
            assert entered.wait(timeout=10)
            assert api.get("/api/v1/health").status_code == 200
            assert not generating.done()
            renamed = api.patch(project, headers=owner, json={"name": "اسم أحدث"})
            assert renamed.status_code == 200 and renamed.json()["version"] == 2
        finally:
            proceed.set()
        response = generating.result(timeout=20)

    assert response.status_code == 201, response.text
    saved = response.json()
    result = saved["result"]
    assert saved["project_version"] == 1
    assert result["algorithm"] == "NSGA-II" and result["settings"]["budget_mode"] == "soft"
    assert result["geometry_settings"]["seed"] == 187
    assert result["alternatives"] and saved["alternative_count"] == len(result["alternatives"])
    assert all(float(row["evaluation"]["budget"]["overrun_amount"]) > 0 for row in result["alternatives"])
    path = f'{project}/generations/{saved["id"]}'
    assert api.get(path, headers=owner).json() == saved
    assert api.get(path, headers=stranger).status_code == 404
    assert api.get(f"{project}/generations", headers=owner).json()[0]["id"] == saved["id"]

    alternatives = api.get(f"{project}/alternatives", headers=owner).json()
    assert {row["id"] for row in alternatives} == set(saved["alternative_ids"].values())
    alternative_path = f'/api/v1/alternatives/{alternatives[0]["id"]}'
    assert api.get(alternative_path, headers=owner).json() == alternatives[0]
    assert api.get(alternative_path, headers=stranger).status_code == 404
    evaluation = api.get(f"{alternative_path}/evaluation", headers=owner)
    assert evaluation.json() == alternatives[0]["evaluation"]
    constraints = api.get(f"{alternative_path}/constraints", headers=owner)
    assert constraints.json() == evaluation.json()["assessment"]
    assert api.get(f"{alternative_path}/constraints", headers=stranger).status_code == 404


def test_identical_request_returns_saved_attempt_even_when_no_alternatives(api):
    assert register(api, "dedup.owner").status_code == 201
    owner = bearer(login(api, "dedup.owner"))
    requirements = json.loads((FIXTURES / "residential_villa.json").read_text())
    requirements["budget"]["amount"] = "1"
    created = api.post(PROJECTS, headers=owner, json={"name": "تجربة السقف", "requirements": requirements})
    project = f'{PROJECTS}/{created.json()["id"]}'
    payload = {
        "expected_version": 1,
        "assessment": {"evaluation": {"cost_rate": {"amount_per_m2": "10", "currency": "YER", "source": "synthetic"}}},
        "optimization": {"budget_mode": "hard", "population_size": 8, "generations": 2},
    }
    failed = api.post(f"{project}/generate", headers=owner, json=payload)
    assert failed.status_code == 201, failed.text
    assert failed.json()["result"]["issue"]["code"] == "no_feasible_alternatives"
    assert failed.json()["alternative_count"] == 0
    repeated = api.post(f"{project}/generate", headers=owner, json=payload)
    assert repeated.status_code == 200
    assert repeated.json() == failed.json()


def test_generation_rolls_back_if_check_linking_fails(api, monkeypatch):
    assert register(api, "rollback.owner").status_code == 201
    owner = bearer(login(api, "rollback.owner"))
    requirements = json.loads((FIXTURES / "residential_villa.json").read_text())
    project = api.post(PROJECTS, headers=owner, json={"name": "اختبار التراجع", "requirements": requirements})
    assert project.status_code == 201
    path = f'{PROJECTS}/{project.json()["id"]}'
    payload = {
        "expected_version": 1,
        "geometry": {"seed": 187, "requested": 2},
        "assessment": json.loads((FIXTURES / "experimental_residential_assessment.json").read_text()),
        "optimization": {"population_size": 8, "generations": 2},
    }

    def fail_after_flush(*args):
        raise RuntimeError("Injected failure after flushing the generation")

    with monkeypatch.context() as patch:
        patch.setattr(generation, "link_catalog_checks", fail_after_flush)
        with pytest.raises(RuntimeError, match="Injected failure"):
            api.post(f"{path}/generate", headers=owner, json=payload)

    for resource in ("generations", "alternatives"):
        response = api.get(f"{path}/{resource}", headers=owner)
        assert response.status_code == 200
        assert response.json() == []
    retry = api.post(f"{path}/generate", headers=owner, json=payload)
    assert retry.status_code == 201
    assert retry.json()["alternative_count"] > 0
