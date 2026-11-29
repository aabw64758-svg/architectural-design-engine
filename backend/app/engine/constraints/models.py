from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, StringConstraints, computed_field, model_validator

from app.schemas.requirements import BuildingType, Facade


class PolicyModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


Category = Literal["geometry", "user", "yemeni_legal", "experimental"]
Severity = Literal["hard", "soft"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
RuleId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")]
PositiveAmount = Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=6)]
PositiveRatio = Annotated[Decimal, Field(gt=0, le=1)]


class CheckStatus(StrEnum):
    PASSED = "Passed"
    FAILED = "Failed"
    NOT_APPLICABLE = "Not Applicable"
    NOT_EVALUATED = "Not Evaluated"


class RuleScope(PolicyModel):
    building_types: tuple[BuildingType, ...] = Field(default=(), max_length=2)
    min_floors: int = Field(default=1, ge=1, le=3, strict=True)
    max_floors: int = Field(default=3, ge=1, le=3, strict=True)

    @model_validator(mode="after")
    def check_range(self) -> "RuleScope":
        if self.min_floors > self.max_floors:
            raise ValueError("Rule floor scope is empty")
        return self


class IntegrityParameters(PolicyModel):
    kind: Literal["geometry_integrity"] = "geometry_integrity"


class ProgramParameters(PolicyModel):
    kind: Literal["room_program"] = "room_program"


class MinimumAreaParameters(PolicyModel):
    kind: Literal["min_room_area"] = "min_room_area"
    area_m2: PositiveAmount
    room_type: Text | None = None


class MinimumCountParameters(PolicyModel):
    kind: Literal["min_room_count"] = "min_room_count"
    count: int = Field(ge=1, strict=True)
    room_type: Text


class MaximumFloorParameters(PolicyModel):
    kind: Literal["max_floor_count"] = "max_floor_count"
    count: int = Field(ge=1, le=3, strict=True)


class MaximumFootprintParameters(PolicyModel):
    kind: Literal["max_footprint_ratio"] = "max_footprint_ratio"
    ratio: PositiveRatio


class MaximumFloorAreaRatioParameters(PolicyModel):
    kind: Literal["max_floor_area_ratio"] = "max_floor_area_ratio"
    ratio: PositiveAmount


class MinimumSetbackParameters(PolicyModel):
    kind: Literal["min_setback"] = "min_setback"
    side: Facade | Literal["front", "rear", "left", "right"]
    distance_m: Decimal = Field(ge=0, max_digits=8, decimal_places=3)


class MaximumHeightParameters(PolicyModel):
    kind: Literal["max_height"] = "max_height"
    height_m: PositiveAmount


class MinimumGlazingParameters(PolicyModel):
    kind: Literal["min_glazing_ratio"] = "min_glazing_ratio"
    ratio: PositiveRatio
    room_type: Text | None = None


class MinimumOpenableParameters(PolicyModel):
    kind: Literal["min_openable_ratio"] = "min_openable_ratio"
    ratio: PositiveRatio
    room_type: Text | None = None


class MaximumCostParameters(PolicyModel):
    kind: Literal["max_cost"] = "max_cost"
    amount: PositiveAmount
    currency: Currency


Parameters = Annotated[
    IntegrityParameters | ProgramParameters | MinimumAreaParameters | MinimumCountParameters
    | MaximumFloorParameters | MaximumFootprintParameters | MaximumFloorAreaRatioParameters
    | MinimumSetbackParameters
    | MaximumHeightParameters | MinimumGlazingParameters | MinimumOpenableParameters | MaximumCostParameters,
    Field(discriminator="kind"),
]


class RuleDefinition(PolicyModel):
    id: RuleId
    name: Text
    description: Text
    category: Category
    severity: Severity
    version: int = Field(default=1, strict=True, ge=1)
    params: Parameters
    scope: RuleScope = Field(default_factory=RuleScope)
    active: bool = True
    verification: Literal["unverified", "verified"] = "unverified"
    legal_source: AnyHttpUrl | None = None
    article_reference: Text | None = None

    @model_validator(mode="after")
    def check_legal_metadata(self) -> "RuleDefinition":
        if self.category == "yemeni_legal" and self.verification == "verified" and (
            self.legal_source is None or self.article_reference is None
        ):
            raise ValueError("A verified legal rule needs a source and article reference")
        return self


class RuleCheck(PolicyModel):
    rule: RuleDefinition
    status: CheckStatus
    measured: Decimal | None = None
    required: Decimal | None = None
    unit: str | None = None
    reason: str


class ConstraintReport(PolicyModel):
    checks: tuple[RuleCheck, ...]
    legal_status: Literal["not_evaluated"] = "not_evaluated"

    @computed_field
    @property
    def eligible(self) -> bool:
        return all(
            check.rule.severity != "hard" or check.status in (CheckStatus.PASSED, CheckStatus.NOT_APPLICABLE)
            for check in self.checks
        )


@dataclass(frozen=True)
class RuleMeasurements:
    estimated_cost: Decimal | None = None
    building_height_m: Decimal | None = None
    glazing_ratios: Mapping[str, Decimal] | None = None
    openable_ratios: Mapping[str, Decimal] | None = None
