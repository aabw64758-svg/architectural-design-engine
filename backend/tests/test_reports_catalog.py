from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from uuid import UUID

from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.models import ConstraintCheckResult
from test_accounts_projects import PROJECTS, bearer, login, register


FIXTURES = Path(__file__).parent / "fixtures"
CATALOG = "/api/v1/admin/constraints"


def sample_project(api, owner, name):
    requirements = json.loads((FIXTURES / "residential_villa.json").read_text())
    created = api.post(PROJECTS, headers=owner, json={"name": name, "requirements": requirements})
    assert created.status_code == 201, created.text
    return f'{PROJECTS}/{created.json()["id"]}'


def generation():
    return {
        "expected_version": 1, "geometry": {"seed": 187, "requested": 2},
        "assessment": json.loads((FIXTURES / "experimental_residential_assessment.json").read_text()),
        "optimization": {"population_size": 8, "generations": 2},
    }


def test_pdf_uses_saved_snapshot_and_requires_ownership(api):
    assert register(api, "report.owner").status_code == 201
    assert register(api, "report.stranger").status_code == 201
    owner = bearer(login(api, "report.owner"))
    stranger = bearer(login(api, "report.stranger"))
    name = 'Phase7 PDF Fixture <img src="https://example.invalid/">'
    project = sample_project(api, owner, name)
    run = api.post(f"{project}/generate", headers=owner, json=generation())
    assert run.status_code == 201, run.text
    assert api.patch(project, headers=owner, json={"name": "Changed after generation"}).status_code == 200

    alternative_id = next(iter(run.json()["alternative_ids"].values()))
    path = f"/api/v1/alternatives/{alternative_id}/reports"
    assert api.get(path, headers=owner).json() == []
    assert api.get(path, headers=stranger).status_code == 404
    assert api.post(path, headers=stranger).status_code == 404

    with ThreadPoolExecutor(max_workers=2) as requests:
        replies = [requests.submit(api.post, path, headers=owner) for _ in range(2)]
        created, cached = sorted((reply.result() for reply in replies), key=lambda reply: -reply.status_code)
    assert created.status_code == 201, created.text
    assert cached.status_code == 200 and cached.json() == created.json()
    report = created.json()
    assert api.get(path, headers=owner).json() == [report]
    repeated = api.post(path, headers=owner)
    assert repeated.status_code == 200 and repeated.json() == report
    download = f'/api/v1/reports/{report["id"]}/download'
    assert api.get(download).status_code == 401
    assert api.get(download, headers=stranger).status_code == 404
    content = api.get(download, headers=owner)
    assert content.status_code == 200
    assert content.headers["content-type"] == "application/pdf"
    assert content.headers["cache-control"] == "private, no-store"
    assert "attachment" in content.headers["content-disposition"]
    assert content.content.startswith(b"%PDF-")
    assert len(content.content) == report["size"]
    assert sha256(content.content).hexdigest() == report["checksum"]
    reader = PdfReader(BytesIO(content.content))
    assert len(reader.pages) >= 4
    assert name in reader.metadata.title
    all_text = " ".join(page.extract_text() for page in reader.pages)
    assert "Phase7 PDF Fixture" in all_text
    assert "Changed after generation" not in all_text
    assert "YER" in all_text
    assert any(ord(letter) in range(0x600, 0x700) for letter in all_text)
    expected_notice = (
        "هذا المخطط ناتج عن نظام توليد معماري ذكي، ويُعد تصورًا أوليًا لأغراض الدراسة والمقارنة، "
        "ولا يمثل اعتمادًا هندسيًا نهائيًا أو مخططًا صالحًا للتنفيذ قبل مراجعته واعتماده من المهندس المختص"
    )
    assert expected_notice in " ".join(reader.pages[0].extract_text().split())
    assert not reader.pages[0].get("/Annots")


def rule_data():
    return {
        "id": "qa.experimental.height", "name": "قيد اختبار", "description": "سقف تجريبي",
        "category": "experimental", "severity": "soft", "active": True,
        "params": {"kind": "max_height", "height_m": "10"},
    }


def test_catalog_history_and_active_rules_are_bound_to_generated_checks(api):
    assert register(api, "catalog.user").status_code == 201
    user = bearer(login(api, "catalog.user"))
    admin = bearer(login(api, "test.admin", "test-admin-password"))
    payload = rule_data()
    assert api.get(CATALOG, headers=user).status_code == 403
    assert api.post(CATALOG, headers=user, json=payload).status_code == 403

    response = api.post(CATALOG, headers=admin, json=payload)
    assert response.status_code == 201, response.text
    first = response.json()
    path = f'{CATALOG}/{first["id"]}'
    assert first["version"] == 1 and first["active"]
    assert api.post(CATALOG, headers=admin, json=payload).status_code == 409

    project = sample_project(api, user, "دفعات قاعدة تجريبية")
    initial = api.post(f"{project}/generate", headers=user, json=generation())
    assert initial.status_code == 201, initial.text
    run = initial.json()
    assert run["result"]["alternatives"]
    [linked, *_] = run["result"]["alternatives"]
    rule_check = next(check for check in linked["evaluation"]["assessment"]["checks"] if check["rule"]["id"] == first["id"])
    assert rule_check["status"] == "Passed" and rule_check["rule"]["version"] == 1

    saved_alt = run["alternative_ids"][linked["alternative_id"]]
    with Session(api.app.state.db_engine) as db:
        normalized = db.get(ConstraintCheckResult, (UUID(saved_alt), payload["id"], 1))
        assert normalized and normalized.result["status"] == "Passed"

    definition = {key: value for key, value in payload.items() if key != "id"}
    definition["params"] = {"kind": "max_height", "height_m": "8"}
    body = {"expected_version": 1, "definition": definition}
    updated = api.patch(path, headers=admin, json=body)
    assert updated.status_code == 200 and updated.json()["version"] == 2
    assert api.patch(path, headers=admin, json=body).status_code == 409

    second = api.post(f"{project}/generate", headers=user, json=generation())
    assert second.status_code == 201, second.text
    assert second.json()["id"] != run["id"]
    assert second.json()["result"]["alternatives"]
    checks = second.json()["result"]["alternatives"][0]["evaluation"]["assessment"]["checks"]
    assert any(check["rule"]["id"] == first["id"] and check["rule"]["version"] == 2 and check["status"] == "Failed" for check in checks)

    assert api.delete(f"{path}?expected_version=2", headers=admin).status_code == 204
    history = api.get(f"{path}/versions", headers=admin).json()
    assert [row["version"] for row in history] == [3, 2, 1]
    assert [row["active"] for row in history] == [False, True, True]
    restored = api.get(f'{project}/generations/{run["id"]}', headers=user)
    assert restored.json() == run

    newest = api.post(f"{project}/generate", headers=user, json=generation())
    assert newest.status_code == 201, newest.text
    assert newest.json()["result"]["alternatives"]
    checks = newest.json()["result"]["alternatives"][0]["evaluation"]["assessment"]["checks"]
    assert all(check["rule"]["id"] != first["id"] for check in checks)


def test_catalog_can_archive_legal_draft_without_activating_it(api):
    admin = bearer(login(api, "test.admin", "test-admin-password"))
    draft = {**rule_data(), "id": "qa.legal.draft", "category": "yemeni_legal"}
    denied = api.post(CATALOG, headers=admin, json=draft)
    assert denied.status_code == 422
    assert denied.json()["errors"][0]["code"] == "requirements_catalog_legal_draft"
    saved = api.post(CATALOG, headers=admin, json={**draft, "active": False})
    assert saved.status_code == 201, saved.text
    assert saved.json()["verification"] == "unverified"
    assert not saved.json()["active"]
