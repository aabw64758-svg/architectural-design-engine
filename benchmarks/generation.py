"""Measure fresh generation and snapshot retrieval on a local disposable API."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import statistics
from time import perf_counter
from uuid import uuid4

import httpx


FIXTURES = Path(__file__).resolve().parents[1] / "backend" / "tests" / "fixtures"
SEEDS = (187, 188, 189)


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def checked(response: httpx.Response, expected_status: int) -> dict:
    if response.status_code != expected_status:
        raise RuntimeError(f"{response.request.method} {response.url.path}: HTTP {response.status_code}")
    return response.json()


def measure(api: httpx.Client, case: str, requirements: dict, assessment: dict, requested: int) -> dict:
    credentials = {"username": f"bench.{uuid4().hex[:12]}", "password": uuid4().hex}
    checked(api.post("/auth/register", json=credentials), 201)
    token = checked(api.post("/auth/login", json=credentials), 200)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    project = checked(api.post("/projects", headers=headers, json={
        "name": case, "requirements": requirements,
    }), 201)
    path = f"/projects/{project['id']}"
    samples = []
    settings = {}
    for seed in SEEDS:
        payload = {
            "expected_version": project["version"],
            "geometry": {"seed": seed, "requested": requested},
            "assessment": assessment,
        }
        start = perf_counter()
        response = api.post(f"{path}/generate", headers=headers, json=payload)
        received = perf_counter()
        saved = checked(response, 201)
        restored = checked(api.get(f"{path}/generations/{saved['id']}", headers=headers), 200)
        elapsed = perf_counter() - start
        if saved != restored:
            raise RuntimeError(f"Stored snapshot changed for {case}, seed {seed}")
        result = saved["result"]
        settings = result["settings"]
        ids = {entry["alternative_id"] for entry in result["alternatives"]}
        if len(ids) != saved["alternative_count"]:
            raise RuntimeError(f"Unexpected duplicate or mismatched saved count for {case}, seed {seed}")
        samples.append({
            "seed": seed,
            "saved": saved["alternative_count"],
            "pareto_size": result["pareto_front_size"],
            "candidate_evaluations": result["evaluations"],
            "issue": None if result["issue"] is None else result["issue"]["code"],
            "generation_seconds": round(received - start, 3),
            "generation_and_readback_seconds": round(elapsed, 3),
            "meets_target": 5 <= saved["alternative_count"] <= 10 and elapsed < 50,
        })
    return {
        "case": case,
        "site": requirements["site"],
        "floors": requirements["floor_count"],
        "rooms": sum(room["count"] for room in requirements["rooms"]),
        "requested": requested,
        "settings": settings,
        "samples": samples,
        "median_generation_seconds": statistics.median(sample["generation_seconds"] for sample in samples),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="Local disposable API port")
    args = parser.parse_args()
    villa = fixture("residential_villa.json")
    house = deepcopy(villa)
    house.update(
        site={"width": "16", "depth": "16", "main_facade": "south"},
        building_type="detached_house",
        floor_count=1,
        rooms=[{**room, "count": count, "floor": 0} for room, count in zip(villa["rooms"][:4], (2, 1, 1, 1), strict=True)],
    )
    assessment = fixture("experimental_residential_assessment.json")
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}/api/v1", timeout=60, trust_env=False) as api:
        if checked(api.get("/health"), 200)["status"] != "ready":
            raise RuntimeError("The API and its database must be ready")
        results = [
            measure(api, "villa", villa, assessment, requested=10),
            measure(api, "detached_house", house, assessment, requested=5),
        ]
    print(json.dumps(results, indent=2))
    return int(not all(sample["meets_target"] for case in results for sample in case["samples"]))


if __name__ == "__main__":
    raise SystemExit(main())
