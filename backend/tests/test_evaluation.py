from decimal import Decimal
from pathlib import Path
import json
import subprocess
import sys

import pytest
from pydantic import ValidationError

from app.engine.constraints.models import CheckStatus, ConstraintReport, RuleCheck, RuleDefinition
from app.engine.evaluation.metrics import constraint_metric, evaluate_plan, opening_ratio
from app.engine.evaluation.models import EvaluationInputs, RatioTargets
from app.engine.generation.layout import GenerationSettings, generate_layouts
from app.engine.geometry.models import BuildingPlan, Rect, Space, Window
from app.engine.geometry.walls import assemble_floor, centred_opening
from app.engine.ranking.weighted import RankingWeights, rank_alternatives
from app.schemas.requirements import ProjectRequirements


FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample():
    requirements = ProjectRequirements.model_validate({
        "site": {"width": 12, "depth": 12, "main_facade": "south"},
        "building_type": "detached_house",
        "floor_count": 1,
        "rooms": [{
            "room_type": "غرفة نوم", "count": 1, "min_area_m2": 12, "target_area_m2": 60, "floor": 0,
        }],
        "budget": {"amount": 1000, "currency": "YER"},
    })
    site = Rect(x=0, y=0, width=12, depth=12)
    boundary = Rect(x=1, y=1, width=10, depth=10)
    spaces = (
        Space(id="corridor", kind="corridor", bounds=Rect(x=1, y=1, width=4, depth=10)),
        Space(id="room", kind="room", room_type="غرفة نوم", program_index=0,
              bounds=Rect(x=5, y=1, width=6, depth=10)),
    )
    floor = assemble_floor(0, boundary, spaces, "south")
    return BuildingPlan(site=site, buildable=site, entrance_side="south", floors=(floor,), stairs=()), requirements


@pytest.fixture
def inputs():
    return EvaluationInputs.model_validate({
        "cost_rate": {"amount_per_m2": "20", "currency": "YER", "source": "test rate"},
        "glazing_height_m": "2.5",
        "openable_fraction": "0.5",
        "floor_heights_m": ["3"],
        "lighting_targets": {"by_room_type": {" غرفة نوم ": "0.1"}},
        "ventilation_targets": {"default": "0.1"},
        "private_room_types": ["غرفة نوم"],
        "privacy_reference_hops": 4,
    })


def make_rule(kind, *, severity="soft", category="experimental", **params):
    return RuleDefinition.model_validate({
        "id": f"test.{kind}",
        "name": kind,
        "description": "synthetic test rule",
        "category": category,
        "severity": severity,
        "params": {"kind": kind, **params},
    })


def check_one(plan, requirements, inputs, rule):
    return evaluate_plan(plan, requirements, inputs, (rule,)).assessment.checks[-1]


def test_six_measured_indicators(sample, inputs):
    plan, requirements = sample
    result = evaluate_plan(plan, requirements, inputs)
    assert result.space_utilization.value == Decimal("0.6")
    assert result.estimated_cost.value == 2000
    assert result.estimated_cost.unit == "YER"
    assert result.cost_to_budget == 2
    assert result.estimated_cost.score == Decimal(1) / 3
    assert result.natural_lighting.value == Decimal("0.05")
    assert result.natural_lighting.score == Decimal("0.5")
    assert result.ventilation.value == Decimal("0.025")
    assert result.ventilation.score == Decimal("0.25")
    assert result.privacy.value == 2
    assert result.privacy.score == Decimal("0.5")
    assert result.constraint_satisfaction.value == 1
    assert result.constraint_coverage.fraction == 1
    assert result.assessment.legal_status == "not_evaluated"


def test_opening_scores_weight_room_areas_and_record_opposed_windows(sample, inputs):
    first = Space(id="small", kind="room", bounds=Rect(x=0, y=0, width=4, depth=5))
    second = Space(id="large", kind="room", bounds=Rect(x=4, y=0, width=8, depth=10))
    metric = opening_ratio(
        [first, second], {"small": Decimal(2), "large": Decimal(4)},
        RatioTargets(default="0.1"), "synthetic",
    )
    assert metric.value == Decimal("0.06")
    assert metric.score == Decimal("0.6")

    plan, requirements = sample
    [floor] = plan.floors
    opposed = tuple(
        Window(wall_id=wall.id, room_id="room", segment=centred_opening(wall, Decimal("1")))
        for wall in floor.walls
        if wall.exterior and wall.segment.horizontal and wall.space_ids == ("room",)
    )
    assert len(opposed) == 2
    result = evaluate_plan(plan.model_copy(update={"floors": (
        floor.model_copy(update={"windows": opposed}),
    )}), requirements, inputs)
    assert result.assessment.eligible
    assert result.opposite_opening_rooms == ("room",)


def test_cost_uses_same_currency_and_rejects_invalid_geometry(sample, inputs):
    plan, requirements = sample
    foreign = inputs.model_copy(update={"cost_rate": inputs.cost_rate.model_copy(update={"currency": "USD"})})
    result = evaluate_plan(plan, requirements, foreign, budget_severity="soft")
    assert result.estimated_cost.value is None
    assert result.assessment.checks[-1].status == CheckStatus.NOT_EVALUATED

    [floor] = plan.floors
    malformed = plan.model_copy(update={"floors": (floor.model_copy(update={"doors": ()}),)})
    result = evaluate_plan(malformed, requirements, inputs, budget_severity="hard")
    assert not result.assessment.eligible
    assert result.estimated_cost.value is result.privacy.value is None
    assert result.assessment.checks[-1].status == CheckStatus.NOT_EVALUATED


def test_missing_inputs_differ_from_zero_ventilation(sample, inputs):
    plan, requirements = sample
    missing = evaluate_plan(plan, requirements, EvaluationInputs(), budget_severity="hard")
    assert missing.estimated_cost.value is None and missing.privacy.value is None
    assert missing.natural_lighting.value is None and missing.ventilation.value is None
    assert not missing.assessment.eligible
    assert missing.assessment.checks[-1].status == CheckStatus.NOT_EVALUATED

    closed = inputs.model_copy(update={"openable_fraction": Decimal(0)})
    result = evaluate_plan(plan, requirements, closed)
    assert result.ventilation.value == result.ventilation.score == 0
    assert result.opposite_opening_rooms == ()
    assert result.natural_lighting.value > 0


@pytest.mark.parametrize(
    ("rule_kind", "field", "boundary", "pass_limit", "fail_limit", "parameters"),
    [
        ("min_setback", "distance_m", "1", "0.9", "1.01", {"side": "south"}),
        ("max_footprint_ratio", "ratio", None, "0.9", "0.6", {}),
        ("max_floor_area_ratio", "ratio", None, "0.9", "0.6", {}),
        ("max_height", "height_m", "3", "3.001", "2.999", {}),
        ("min_glazing_ratio", "ratio", "0.05", "0.04", "0.051", {"room_type": "غرفة نوم"}),
        ("min_openable_ratio", "ratio", "0.025", "0.02", "0.026", {"room_type": "غرفة نوم"}),
        ("min_room_area", "area_m2", "60", "59", "61", {}),
        ("min_room_count", "count", 1, 1, 2, {"room_type": "غرفة نوم"}),
        ("max_cost", "amount", "2000", "2001", "1999", {"currency": "YER"}),
    ],
)
def test_rules_measure_required_limits_including_boundary(
    sample, inputs, rule_kind, field, boundary, pass_limit, fail_limit, parameters,
):
    plan, requirements = sample
    if boundary is None:
        # 100/144 repeats in decimal. Use a site with exact ground coverage of 0.8.
        site = Rect(x=0, y=0, width="12.5", depth=10)
        ground = Rect(x=0, y=0, width=10, depth=10)
        spaces = (
            Space(id="corridor", kind="corridor", bounds=Rect(x=0, y=0, width=4, depth=10)),
            Space(id="room", kind="room", room_type="غرفة نوم", program_index=0,
                  bounds=Rect(x=4, y=0, width=6, depth=10)),
        )
        plan = plan.model_copy(update={"site": site, "buildable": site, "floors": (assemble_floor(0, ground, spaces, "south"),)})
        requirements = requirements.model_copy(update={"site": requirements.site.model_copy(update={
            "width": site.width, "depth": site.depth,
        })})
        boundary = "0.8"

    for threshold, expected in (
        (pass_limit, CheckStatus.PASSED),
        (boundary, CheckStatus.PASSED),
        (fail_limit, CheckStatus.FAILED),
    ):
        rule = make_rule(rule_kind, **parameters, **{field: threshold})
        check = check_one(plan, requirements, inputs, rule)
        assert check.status == expected
        assert check.measured == Decimal(boundary)
        assert check.required == Decimal(threshold)


def test_scope_disabled_legal_and_missing_measurement_statuses(sample, inputs):
    plan, requirements = sample
    height = make_rule("max_height", height_m=5)
    out_of_scope = RuleDefinition.model_validate({
        **height.model_dump(), "id": "test.outside", "scope": {"building_types": ["villa"]},
    })
    disabled = height.model_copy(update={"active": False})
    unverified = RuleDefinition.model_validate({
        **height.model_dump(), "id": "test.legal", "category": "yemeni_legal", "severity": "hard",
        "verification": "verified", "article_reference": "synthetic", "legal_source": "https://example.invalid/",
    })
    for rule in (out_of_scope, disabled):
        assert check_one(plan, requirements, inputs, rule).status == CheckStatus.NOT_APPLICABLE
    assert check_one(plan, requirements, inputs, unverified).status == CheckStatus.NOT_EVALUATED
    assert check_one(plan, requirements, EvaluationInputs(), height).status == CheckStatus.NOT_EVALUATED
    assert check_one(plan, requirements, inputs, make_rule("max_floor_count", count=1)).status == CheckStatus.PASSED
    assert check_one(
        plan, requirements, inputs, make_rule("min_glazing_ratio", ratio="0.1", room_type="غرفة أخرى"),
    ).status == CheckStatus.NOT_APPLICABLE


def test_cardinal_setback_with_unknown_orientation_is_not_evaluated(sample, inputs):
    plan, requirements = sample
    requirements = requirements.model_copy(update={"site": requirements.site.model_copy(update={"main_facade": None})})
    rule = make_rule("min_setback", distance_m="1", side="south")
    assert check_one(plan, requirements, inputs, rule).status == CheckStatus.NOT_EVALUATED
    front = make_rule("min_setback", distance_m="1", side="front")
    assert check_one(plan, requirements, inputs, front).status == CheckStatus.PASSED


def test_ground_coverage_and_total_area_ratio_are_distinct():
    payload = json.loads((FIXTURES / "residential_villa.json").read_text())
    payload["floor_count"] = 2
    payload["rooms"][-1]["floor"] = 1
    requirements = ProjectRequirements.model_validate(payload)
    [plan] = generate_layouts(requirements, GenerationSettings(requested=1)).alternatives
    checks = (
        make_rule("max_footprint_ratio", ratio=1),
        make_rule("max_floor_area_ratio", ratio="1.99"),
        make_rule("max_floor_count", count=3),
    )
    assessment = evaluate_plan(plan, requirements, EvaluationInputs(), checks).assessment
    ground, aggregate, floors = assessment.checks[-3:]
    assert ground.status == CheckStatus.PASSED and ground.measured == 1
    assert aggregate.status == CheckStatus.FAILED and aggregate.measured == 2
    assert floors.status == CheckStatus.PASSED
    assert check_one(
        plan, requirements, EvaluationInputs(), make_rule("max_floor_count", count=2),
    ).status == CheckStatus.PASSED
    assert check_one(
        plan, requirements, EvaluationInputs(), make_rule("max_floor_count", count=1),
    ).status == CheckStatus.FAILED


def test_constraint_coverage_and_deterministic_ranking(sample, inputs):
    plan, requirements = sample
    rule = make_rule("max_height", severity="hard", height_m=2)
    normal = evaluate_plan(plan, requirements, inputs)
    blocked = evaluate_plan(plan, requirements, inputs, (rule,))
    unknown = evaluate_plan(plan, requirements, EvaluationInputs())
    assert not blocked.assessment.eligible
    assert blocked.constraint_satisfaction.value == Decimal(2) / 3

    ranking = rank_alternatives(
        {"b": normal, "a": normal, "c": blocked, "d": unknown},
        RankingWeights(weights={"space_utilization": 2, "natural_lighting": 1}),
    )
    assert [entry.alternative_id for entry in ranking.ranked] == ["a", "b"]
    assert ranking.ranked[0].score == Decimal("1.7") / 3
    assert [row.reason for row in ranking.unranked] == ["hard_constraint", "missing_metrics"]
    assert ranking.unranked[-1].missing_metrics == ("natural_lighting",)

    evidence = ConstraintReport(checks=(
        RuleCheck(rule=rule, status=CheckStatus.NOT_EVALUATED, reason="unknown"),
    ))
    metric, coverage = constraint_metric(evidence)
    assert metric.value is None
    assert coverage.fraction == 0


def test_catalog_only_accepts_typed_rule_parameters(sample, inputs):
    plan, requirements = sample
    with pytest.raises(ValidationError):
        make_rule("script", expression="arbitrary expression")
    repeated = make_rule("max_height", height_m=3)
    with pytest.raises(ValueError, match="distinct rule versions"):
        evaluate_plan(plan, requirements, inputs, (repeated, repeated))


def test_cli_produces_experimental_assessment_and_ordering():
    target = FIXTURES / "residential_villa.json"
    policy = FIXTURES / "experimental_residential_assessment.json"
    result = subprocess.run(
        [sys.executable, "-m", "app.engine", str(target), "--count", "5", "--assessment", str(policy)],
        cwd=FIXTURES.parent.parent, capture_output=True, encoding="utf-8", check=True,
    )
    output = json.loads(result.stdout)
    assert len(output["ranking"]["ranked"]) == 5
    for alternative in output["alternatives"]:
        assessment = alternative["evaluation"]["assessment"]
        assert assessment["legal_status"] == "not_evaluated"
        assert assessment["eligible"] is True
