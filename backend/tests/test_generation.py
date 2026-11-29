from collections import Counter
from decimal import Decimal
from itertools import combinations
from pathlib import Path
import subprocess
import sys

import pytest

from app.engine import GenerationResult, GenerationSettings, generate_layouts
from app.engine.generation.layout import layout_fingerprint
from app.engine.geometry.models import Rect
from app.engine.geometry.validation import validate_plan
from app.schemas.requirements import ProjectRequirements


FIXTURE = Path(__file__).parent / "fixtures" / "residential_villa.json"


def villa_requirements() -> ProjectRequirements:
    return ProjectRequirements.model_validate_json(FIXTURE.read_bytes())


def requirements_for(levels, facade):
    payload = villa_requirements().model_dump(exclude_computed_fields=True)
    payload["floor_count"] = levels
    payload["site"]["main_facade"] = facade
    payload["site"]["width"] = "18.111"
    payload["site"]["depth"] = "18.111" if facade is None else "22.143"
    payload["rooms"][-1]["floor"] = levels - 1
    return ProjectRequirements.model_validate(payload)


def small_requirements(width, depth, room_area, floor=None, levels=1, count=1):
    return ProjectRequirements.model_validate({
        "site": {"width": width, "depth": depth},
        "building_type": "detached_house",
        "floor_count": levels,
        "rooms": [{
            "room_type": "صالة",
            "count": count,
            "min_area_m2": room_area,
            "target_area_m2": room_area,
            "floor": floor,
        }],
        "budget": {"amount": 25000, "currency": "YER"},
    })


@pytest.mark.parametrize(
    ("levels", "facade"),
    [(1, None), (1, "south"), (2, "north"), (3, "east"), (3, "west")],
)
def test_plans_preserve_room_program_site_bounds_and_access(levels, facade):
    requirements = requirements_for(levels, facade)
    settings = GenerationSettings(seed=29, requested=5, inset_m="0.25")
    result = generate_layouts(requirements, settings)

    assert len(result.alternatives) == 5 and result.issue is None
    assert len({layout_fingerprint(plan) for plan in result.alternatives}) == 5

    for plan in result.alternatives:
        assert validate_plan(plan, requirements) == ()
        assert plan.entrance_side == (facade or "south")
        assert plan.site.contains(plan.buildable)
        assert plan.buildable.x == plan.buildable.y == settings.inset_m
        assert plan.site.area_m2 == requirements.site.area_m2
        assert len(plan.floors) == levels
        assert sum(door.external_entry for floor in plan.floors for door in floor.doors) == 1

        counts = Counter()
        stairs = []
        for floor in plan.floors:
            rooms = [space for space in floor.spaces if space.kind == "room"]
            for space in floor.spaces:
                assert floor.boundary.contains(space.bounds)
            assert sum(space.bounds.area_m2 for space in floor.spaces) == floor.boundary.area_m2
            assert not any(a.bounds.overlaps(b.bounds) for a, b in combinations(floor.spaces, 2))

            for room in rooms:
                spec = requirements.rooms[room.program_index]
                assert room.bounds.area_m2 >= spec.min_area_m2
                assert spec.floor is None or spec.floor == floor.level
                counts[room.program_index] += 1
            stairs.extend(space for space in floor.spaces if space.kind == "stair")
            assert len(floor.windows) == len(rooms)

        assert counts == {i: spec.count for i, spec in enumerate(requirements.rooms)}
        assert len(plan.stairs) == levels - 1
        assert len(stairs) == (levels if levels > 1 else 0)
        assert len({stair.bounds for stair in stairs}) <= 1


def test_wall_contact_is_not_overlap_and_dimensions_determine_area():
    a = Rect(x=0, y=0, width="3.25", depth=4)
    touching = Rect(x="3.25", y=0, width=2, depth=4)
    overlaps = Rect(x="3.249", y=0, width=2, depth=4)
    assert a.area_m2 == Decimal("13.00")
    assert not a.overlaps(touching)
    assert a.overlaps(overlaps)


def test_validation_rejects_real_overlap_and_space_outside_boundary():
    requirements = requirements_for(1, "south")
    [plan] = generate_layouts(requirements, GenerationSettings(requested=1)).alternatives
    [floor] = plan.floors
    first, second, *others = floor.spaces

    overlapping = second.model_copy(update={"bounds": first.bounds})
    changed = floor.model_copy(update={"spaces": (first, overlapping, *others)})
    broken = plan.model_copy(update={"floors": (changed,)})
    assert "overlapping_spaces" in validate_plan(broken, requirements)

    outside = second.model_copy(update={"bounds": second.bounds.model_copy(update={"x": floor.boundary.right})})
    changed = floor.model_copy(update={"spaces": (first, outside, *others)})
    broken = plan.model_copy(update={"floors": (changed,)})
    assert "space_outside_floor" in validate_plan(broken, requirements)


def test_validation_rejects_missing_doors_and_misaligned_stairs():
    requirements = villa_requirements()
    [plan] = generate_layouts(requirements, GenerationSettings(requested=1)).alternatives
    ground = plan.floors[0]

    missing_wall = ground.model_copy(update={"walls": ground.walls[1:]})
    partial = plan.model_copy(update={"floors": (missing_wall, *plan.floors[1:])})
    assert "invalid_wall_coverage" in validate_plan(partial, requirements)

    [first_room, *_] = [space for space in ground.spaces if space.kind == "room"]
    doors = tuple(door for door in ground.doors if first_room.id not in door.space_ids)
    without_door = ground.model_copy(update={"doors": doors})
    inaccessible = plan.model_copy(update={"floors": (without_door, *plan.floors[1:])})
    assert "unreachable_space" in validate_plan(inaccessible, requirements)

    top = plan.floors[-1]
    spaces = tuple(
        space.model_copy(update={"bounds": space.bounds.model_copy(update={"x": space.bounds.x + 1})})
        if space.kind == "stair" else space
        for space in top.spaces
    )
    misaligned = plan.model_copy(
        update={"floors": (*plan.floors[:-1], top.model_copy(update={"spaces": spaces}))},
    )
    assert "invalid_stair_connection" in validate_plan(misaligned, requirements)
    assert "invalid_stair_connection" in validate_plan(plan.model_copy(update={"stairs": ()}), requirements)


def test_seed_and_serialization_are_repeatable():
    requirements = villa_requirements()
    settings = GenerationSettings(seed=187, requested=10, max_attempts=120)
    first = generate_layouts(requirements, settings)
    assert len(first.alternatives) == 10
    assert generate_layouts(requirements, settings) == first
    decoded = GenerationResult.model_validate_json(first.model_dump_json(exclude_computed_fields=True))
    assert decoded == first
    second = generate_layouts(requirements, GenerationSettings(seed=188, requested=10))
    assert layout_fingerprint(second.alternatives[0]) != layout_fingerprint(first.alternatives[0])


@pytest.mark.parametrize(
    ("dimensions", "code", "expected_attempts"),
    [
        ((3, 12, 6), "buildable_too_small", 0),
        ((5, 7, 28), "area_capacity", 0),
        ((10, 10, 99, 0, 3), "floor_capacity", 0),
        ((4, 3, 6), "search_exhausted", 12),
    ],
)
def test_reports_limit_or_search_exhaustion_without_fabricating_layouts(dimensions, code, expected_attempts):
    result = generate_layouts(small_requirements(*dimensions), GenerationSettings(max_attempts=12))
    assert result.alternatives == ()
    assert result.issue.code == code
    assert result.attempts == expected_attempts


def test_large_room_program_is_not_truncated():
    requirements = small_requirements(40, 100, 2, count=81)
    [plan] = generate_layouts(requirements, GenerationSettings(requested=1)).alternatives
    assert sum(space.kind == "room" for floor in plan.floors for space in floor.spaces) == 81
    assert validate_plan(plan, requirements) == ()


def test_reports_partial_alternatives_when_search_budget_is_reached():
    result = generate_layouts(villa_requirements(), GenerationSettings(requested=4, max_attempts=1))
    assert len(result.alternatives) == 1
    assert result.issue.code == "partial_result"
    assert result.attempts == 1


def test_standalone_cli_produces_round_trippable_geometry():
    completed = subprocess.run(
        [sys.executable, "-m", "app.engine", str(FIXTURE), "--seed", "44", "--count", "2"],
        cwd=FIXTURE.parents[2], capture_output=True, encoding="utf-8", check=True,
    )
    result = GenerationResult.model_validate_json(completed.stdout)
    assert len(result.alternatives) == 2
    assert all(not validate_plan(plan, villa_requirements()) for plan in result.alternatives)
