from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.engine.constraints.models import PolicyModel
from app.engine.evaluation.batch import AssessmentConfig
from app.engine.evaluation.models import Evaluation
from app.engine.generation.layout import GenerationIssue, GenerationSettings
from app.engine.geometry.models import BuildingPlan
from app.engine.ranking.weighted import Ranking


Objective = Literal["space_utilization", "penalized_cost", "natural_lighting", "ventilation", "privacy"]
BudgetMode = Literal["soft", "hard"]


class OptimizationSettings(PolicyModel):
    population_size: int = Field(default=40, strict=True, ge=8, le=80)
    generations: int = Field(default=14, strict=True, ge=2, le=40)
    budget_mode: BudgetMode = "soft"
    budget_penalty_factor: Decimal = Field(default=Decimal(1), gt=0, le=100, decimal_places=6)
    max_seconds: float | None = Field(default=None, gt=0, le=45)


class OptimizedAlternative(PolicyModel):
    alternative_id: str
    plan: BuildingPlan
    evaluation: Evaluation
    objectives: dict[Objective, float]


class OptimizationIssue(PolicyModel):
    code: Literal["missing_cost_rate", "no_feasible_alternatives", "partial_front", "time_limit"]
    message: str


class OptimizationResult(PolicyModel):
    engine_version: Literal["0.5.0"] = "0.5.0"
    algorithm: Literal["NSGA-II"] = "NSGA-II"
    geometry_settings: GenerationSettings
    settings: OptimizationSettings
    assessment: AssessmentConfig
    objectives: tuple[Objective, ...]
    unavailable_objectives: tuple[Objective, ...]
    evaluations: int = 0
    placement_rejections: int = 0
    hard_rejections: int = 0
    pareto_front_size: int = 0
    alternatives: tuple[OptimizedAlternative, ...] = ()
    ranking: Ranking | None = None
    issue: OptimizationIssue | GenerationIssue | None = None
