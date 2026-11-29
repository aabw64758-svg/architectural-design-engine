from decimal import Decimal
from typing import Literal

from pydantic import Field, field_validator

from app.engine.constraints.models import ConstraintReport, Currency, PolicyModel, PositiveAmount, PositiveRatio, Text
from app.schemas.requirements import room_key


class CostRate(PolicyModel):
    amount_per_m2: PositiveAmount
    currency: Currency
    source: Text


class RatioTargets(PolicyModel):
    default: PositiveRatio | None = None
    by_room_type: dict[Text, PositiveRatio] = Field(default_factory=dict, max_length=100)

    @field_validator("by_room_type")
    @classmethod
    def normalize_types(cls, targets: dict[str, Decimal]) -> dict[str, Decimal]:
        normalized = {room_key(key): value for key, value in targets.items()}
        if len(normalized) != len(targets):
            raise ValueError("Room types must be unique")
        return normalized

    def get(self, room_type: str) -> Decimal | None:
        return self.by_room_type.get(room_key(room_type), self.default)


class EvaluationInputs(PolicyModel):
    cost_rate: CostRate | None = None
    glazing_height_m: PositiveAmount | None = None
    floor_heights_m: tuple[PositiveAmount, ...] | None = Field(default=None, min_length=1, max_length=3)
    openable_fraction: Decimal | None = Field(default=None, ge=0, le=1)
    lighting_targets: RatioTargets = Field(default_factory=RatioTargets)
    ventilation_targets: RatioTargets = Field(default_factory=RatioTargets)
    private_room_types: tuple[Text, ...] | None = Field(default=None, max_length=100)
    privacy_reference_hops: int | None = Field(default=None, ge=1, strict=True)


MetricName = Literal[
    "space_utilization", "estimated_cost", "natural_lighting", "ventilation", "privacy",
    "constraint_satisfaction",
]


class Metric(PolicyModel):
    value: Decimal | None = None
    unit: str
    score: Decimal | None = Field(default=None, ge=0, le=1)
    note: str


class Coverage(PolicyModel):
    passed: int
    failed: int
    not_applicable: int
    not_evaluated: int
    fraction: Decimal | None


class BudgetOutcome(PolicyModel):
    target: Decimal
    currency: Currency
    overrun_amount: Decimal
    overrun_percent: Decimal
    penalty: Decimal
    penalized_cost_ratio: Decimal


class Evaluation(PolicyModel):
    formula_version: Literal["1.0", "1.1"] = "1.1"
    space_utilization: Metric
    estimated_cost: Metric
    natural_lighting: Metric
    ventilation: Metric
    privacy: Metric
    constraint_satisfaction: Metric
    cost_to_budget: Decimal | None
    budget: BudgetOutcome | None = None
    opposite_opening_rooms: tuple[str, ...] | None
    constraint_coverage: Coverage
    assessment: ConstraintReport
