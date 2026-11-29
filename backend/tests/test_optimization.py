from decimal import Decimal
from itertools import combinations
from pathlib import Path
import json
import subprocess
import sys

import numpy as np

from app.engine.evaluation.batch import AssessmentConfig
from app.engine.evaluation.metrics import budget_outcome
from app.engine.generation.layout import GenerationSettings, layout_fingerprint
from app.engine.geometry.validation import validate_plan
from app.engine.optimization import OptimizationResult, OptimizationSettings, optimize_layouts
from app.engine.optimization.nsga2 import dominates
from app.schemas.requirements import Budget, ProjectRequirements


FIXTURES = Path(__file__).parent / "fixtures"


def sample():
    project = ProjectRequirements.model_validate_json((FIXTURES / "residential_villa.json").read_bytes())
    config = AssessmentConfig.model_validate_json((FIXTURES / "experimental_residential_assessment.json").read_bytes())
    return project, config


def test_budget_overrun_reports_amount_percent_and_progressive_penalty():
    project, _ = sample()
    project = project.model_copy(update={"budget": Budget(amount=1000, currency="YER")})
    results = [budget_outcome(Decimal(cost), project, Decimal(1)) for cost in (900, 1000, 1250, 1500)]
    assert [result.overrun_amount for result in results] == [0, 0, 250, 500]
    assert [result.overrun_percent for result in results] == [0, 0, 25, 50]
    assert [result.penalty for result in results] == [0, 0, Decimal("0.0625"), Decimal("0.25")]
    assert [result.penalized_cost_ratio for result in results] == [
        Decimal("0.9"), Decimal(1), Decimal("1.3125"), Decimal("1.75"),
    ]
    assert results[-1].currency == "YER"


def test_nsga2_builds_unique_reproducible_pareto_front():
    project, config = sample()
    geometry = GenerationSettings(seed=187, requested=5)
    settings = OptimizationSettings(population_size=12, generations=4)
    first = optimize_layouts(project, geometry, config, settings)
    second = optimize_layouts(project, geometry, config, settings)
    assert first == second
    assert first.evaluations == 48
    assert first.pareto_front_size >= len(first.alternatives) == 5
    assert len({layout_fingerprint(row.plan) for row in first.alternatives}) == 5
    assert first.objectives == ("space_utilization", "penalized_cost", "natural_lighting", "ventilation", "privacy")
    assert first.ranking and len(first.ranking.ranked) == 5
    for row in first.alternatives:
        assert not validate_plan(row.plan, project)
        assert row.evaluation.assessment.eligible
        assert row.objectives["penalized_cost"] == float(row.evaluation.budget.penalized_cost_ratio)

    objective_rows = [np.asarray([row.objectives[name] for name in first.objectives]) for row in first.alternatives]
    for a, b in combinations(objective_rows, 2):
        assert not dominates(a, b) and not dominates(b, a)

    stored = first.model_dump_json(exclude_computed_fields=True)
    assert OptimizationResult.model_validate_json(stored) == first


def test_over_budget_remains_eligible_unless_hard_cap_is_enabled():
    project, config = sample()
    project = project.model_copy(update={"budget": Budget(amount=1, currency="YER")})
    geometry = GenerationSettings(seed=7, requested=3)
    soft_settings = OptimizationSettings(population_size=8, generations=3)
    soft = optimize_layouts(project, geometry, config, soft_settings)
    assert soft.alternatives and soft.hard_rejections == 0
    for row in soft.alternatives:
        cost = row.evaluation.estimated_cost.value
        budget = row.evaluation.budget
        assert cost > 1 and budget.overrun_amount == cost - 1
        assert budget.overrun_percent == (cost - 1) * 100
        assert budget.penalty > 0
        assert row.evaluation.estimated_cost.score == 1 / (1 + budget.penalized_cost_ratio)
        assert row.evaluation.assessment.eligible
        assert all(check.rule.id != "builtin.budget" for check in row.evaluation.assessment.checks)

    hard = optimize_layouts(project, geometry, config, soft_settings.model_copy(update={"budget_mode": "hard"}))
    assert hard.alternatives == ()
    assert hard.issue.code == "no_feasible_alternatives"
    assert hard.hard_rejections > 0

    normal_project, _ = sample()
    feasible = optimize_layouts(
        normal_project, geometry, config, soft_settings.model_copy(update={"budget_mode": "hard"}),
    )
    assert feasible.alternatives
    assert all(row.evaluation.budget.overrun_amount == 0 for row in feasible.alternatives)


def test_missing_cost_is_explicit_and_optional_objectives_are_excluded():
    project, config = sample()
    geometry = GenerationSettings(requested=2)
    missing = optimize_layouts(project, geometry, AssessmentConfig())
    assert missing.evaluations == 0 and missing.issue.code == "missing_cost_rate"

    only_cost = AssessmentConfig.model_validate({
        "evaluation": {"cost_rate": config.evaluation.cost_rate.model_dump()},
    })
    result = optimize_layouts(project, geometry, only_cost, OptimizationSettings(population_size=8, generations=2))
    assert result.objectives == ("space_utilization", "penalized_cost")
    assert result.unavailable_objectives == ("natural_lighting", "ventilation", "privacy")
    assert result.alternatives


def test_returns_actual_count_when_only_two_distinct_layouts_fit():
    project = ProjectRequirements.model_validate({
        "site": {"width": "3.2", "depth": "1"},
        "building_type": "detached_house",
        "floor_count": 1,
        "rooms": [{"room_type": "صالة", "count": 1, "min_area_m2": "1", "target_area_m2": "1"}],
        "budget": {"amount": 1000, "currency": "YER"},
    })
    policy = AssessmentConfig.model_validate({
        "evaluation": {"cost_rate": {"amount_per_m2": 20, "currency": "YER", "source": "synthetic"}},
    })
    result = optimize_layouts(
        project, GenerationSettings(requested=5), policy, OptimizationSettings(population_size=8, generations=2),
    )
    assert 0 < result.pareto_front_size == len(result.alternatives) <= 2
    assert result.issue.code == "partial_front"


def test_impossible_hard_rule_and_search_time_limit_are_reported():
    project, config = sample()
    config = AssessmentConfig.model_validate({
        **config.model_dump(),
        "rules": [{
            "id": "test.height", "name": "Height", "description": "Synthetic",
            "category": "experimental", "severity": "hard",
            "params": {"kind": "max_height", "height_m": "2"},
        }],
    })
    geometry = GenerationSettings(requested=3)
    settings = OptimizationSettings(population_size=8, generations=2)
    failed = optimize_layouts(project, geometry, config, settings)
    assert failed.hard_rejections and failed.alternatives == ()

    timed = optimize_layouts(project, geometry, config, settings.model_copy(update={"max_seconds": 1e-9}))
    assert timed.issue.code == "time_limit" and timed.alternatives == ()


def test_cli_can_optimize_with_default_soft_budget():
    run = subprocess.run(
        [
            sys.executable, "-m", "app.engine", str(FIXTURES / "residential_villa.json"),
            "--assessment", str(FIXTURES / "experimental_residential_assessment.json"),
            "--optimize", "--population", "8", "--generations", "2", "--count", "2",
        ],
        cwd=FIXTURES.parent.parent, capture_output=True, encoding="utf-8", check=True,
    )
    result = json.loads(run.stdout)
    assert result["algorithm"] == "NSGA-II"
    assert result["settings"]["budget_mode"] == "soft"
    assert result["alternatives"]
