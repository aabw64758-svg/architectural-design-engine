from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from test_accounts_projects import PROJECTS, bearer, login, register


def requirements():
    return {
        "site": {"width": "12.5", "depth": 16, "main_facade": "north"},
        "building_type": "villa",
        "floor_count": 3,
        "rooms": [
            {"room_type": "غرفة نوم", "count": 2, "min_area_m2": 12, "target_area_m2": 15, "floor": 2},
            {"room_type": "صالة", "count": 1, "min_area_m2": 18, "target_area_m2": 22},
        ],
        "budget": {"amount": "23500000.50", "currency": "YER"},
        "min_room_counts": [{"room_type": "غرفة نوم", "min_count": 2}],
    }


def test_residential_requirements_save_and_round_trip(api):
    assert register(api, "villa.owner").status_code == 201
    headers = bearer(login(api, "villa.owner"))
    response = api.post(PROJECTS, headers=headers, json={"name": "فيلا", "requirements": requirements()})
    assert response.status_code == 201, response.text
    project = response.json()
    spec = project["requirements"]
    assert spec["site"]["shape"] == "rectangle"
    assert Decimal(spec["site"]["area_m2"]) == 200
    assert spec["site"]["main_facade"] == "north"
    assert spec["rooms"][0]["floor"] == 2
    assert spec["budget"] == {"amount": "23500000.50", "currency": "YER"}
    assert project["version"] == 1

    path = f'{PROJECTS}/{project["id"]}'
    assert api.get(path, headers=headers).json() == project
    assert api.get(PROJECTS, headers=headers).json() == [project]


def test_migrated_draft_accepts_versioned_square_requirements(api):
    headers = bearer(login(api, "legacy.owner", "legacy-password"))
    [legacy] = api.get(PROJECTS, headers=headers).json()
    assert legacy["name"] == "Legacy draft"
    assert legacy["version"] == 1
    assert legacy["requirements"] is None

    spec = requirements()
    spec["site"] = {"width": 12, "depth": "12.000"}
    spec["building_type"] = "detached_house"
    spec["floor_count"] = 1
    spec["rooms"][0]["floor"] = 0
    path = f'{PROJECTS}/{legacy["id"]}'
    unversioned = api.patch(path, headers=headers, json={"requirements": spec})
    assert unversioned.status_code == 422
    assert unversioned.json()["errors"][0]["code"] == "requirements_version_required"

    updated = api.patch(path, headers=headers, json={"expected_version": 1, "requirements": spec})
    assert updated.status_code == 200, updated.text
    project = updated.json()
    assert project["version"] == 2
    assert project["requirements"]["site"]["main_facade"] is None
    assert project["requirements"]["site"]["shape"] == "square"
    assert Decimal(project["requirements"]["site"]["area_m2"]) == 144

    stale = api.patch(path, headers=headers, json={"expected_version": 1, "name": "stale edit"})
    assert stale.status_code == 409
    spec["site"]["width"] = "12.00"
    no_change = api.patch(path, headers=headers, json={"expected_version": 2, "requirements": spec})
    assert no_change.status_code == 200
    assert no_change.json() == project


@pytest.mark.parametrize(
    ("section", "key", "value", "code"),
    [
        ("", "building_type", "office", "literal_error"),
        ("", "floor_count", 4, "less_than_equal"),
        ("", "floor_count", 0, "greater_than_equal"),
        ("", "floor_count", True, "int_type"),
        ("", "floor_count", 2, "requirements_floor_out_of_range"),
        ("site", "main_facade", "northwest", "literal_error"),
        ("site", "width", 0, "greater_than"),
        ("site", "depth", "-1", "greater_than"),
        ("site", "depth", "Infinity", "finite_number"),
        ("site", "depth", True, "decimal_type"),
        ("site", "shape", "triangle", "extra_forbidden"),
        ("budget", "amount", "-100", "greater_than"),
        ("budget", "currency", "yer", "string_pattern_mismatch"),
        ("room", "room_type", "bed\x00room", "requirements_invalid_room_type"),
        ("room", "count", 1, "requirements_room_count_below_minimum"),
        ("room", "target_area_m2", 10, "requirements_target_below_minimum"),
        ("room", "count", 20, "requirements_floor_area_exceeds_site"),
    ],
)
def test_rejects_invalid_scope_and_contradictory_requirements(api, section, key, value, code):
    spec = requirements()
    owner = bearer(login(api, "legacy.owner", "legacy-password"))
    target = spec["rooms"][0] if section == "room" else spec[section] if section else spec
    target[key] = value

    rejected = api.post(PROJECTS, headers=owner, json={"name": "غير صالح", "requirements": spec})
    assert rejected.status_code == 422, rejected.text
    assert any(issue["code"] == code for issue in rejected.json()["errors"]), rejected.text
    assert "غير صالح" not in rejected.text.replace("المدخلات غير صالحة", "")
    if code == "requirements_floor_area_exceeds_site":
        [issue] = rejected.json()["errors"]
        assert "240" in issue["message"] and "200" in issue["message"]


def test_detects_total_area_even_with_unassigned_rooms(api):
    owner = bearer(login(api, "legacy.owner", "legacy-password"))
    spec = requirements()
    spec["rooms"][0]["floor"] = None
    spec["rooms"][0]["count"] = 50
    response = api.post(PROJECTS, headers=owner, json={"name": "غير ممكن", "requirements": spec})
    assert response.status_code == 422
    assert response.json()["errors"][0]["code"] == "requirements_area_exceeds_site"


def test_parallel_requirement_writes_keep_a_single_update_and_enforce_ownership(api):
    for username in ("requirements.owner", "requirements.stranger"):
        assert register(api, username).status_code == 201
    owner = bearer(login(api, "requirements.owner"))
    stranger = bearer(login(api, "requirements.stranger"))
    new = api.post(PROJECTS, headers=owner, json={"name": "Concurrent project"})
    assert new.status_code == 201
    path = f'{PROJECTS}/{new.json()["id"]}'
    assert api.get(path, headers=stranger).status_code == 404
    assert api.patch(
        path, headers=stranger, json={"expected_version": 1, "requirements": requirements()},
    ).status_code == 404

    def update(direction):
        spec = requirements()
        spec["site"]["main_facade"] = direction
        return api.patch(path, headers=owner, json={"expected_version": 1, "requirements": spec})

    with ThreadPoolExecutor(max_workers=2) as requests:
        results = list(requests.map(update, ("east", "west")))
    assert sorted(result.status_code for result in results) == [200, 409]
    saved = api.get(path, headers=owner).json()
    [accepted] = [result.json() for result in results if result.status_code == 200]
    assert saved == accepted
    assert saved["version"] == 2
