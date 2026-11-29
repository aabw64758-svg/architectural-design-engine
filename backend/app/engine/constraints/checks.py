from collections.abc import Sequence
from decimal import Decimal
from typing import Literal

from app.engine.constraints.models import (
    CheckStatus,
    ConstraintReport,
    IntegrityParameters,
    MaximumCostParameters,
    MaximumFloorAreaRatioParameters,
    MaximumFloorParameters,
    MaximumFootprintParameters,
    MaximumHeightParameters,
    MinimumAreaParameters,
    MinimumCountParameters,
    MinimumGlazingParameters,
    MinimumOpenableParameters,
    MinimumSetbackParameters,
    ProgramParameters,
    RuleCheck,
    RuleDefinition,
    RuleMeasurements,
    Severity,
)
from app.engine.geometry.models import BuildingPlan
from app.engine.geometry.validation import validate_plan
from app.schemas.requirements import ProjectRequirements, room_key


PROGRAM_ISSUES = frozenset({"wrong_facade", "wrong_floors", "wrong_room_counts", "invalid_room_program"})


def project_rules(requirements: ProjectRequirements, budget_severity: Severity | None) -> tuple[RuleDefinition, ...]:
    rules = [
        RuleDefinition(
            id="builtin.geometry", name="سلامة الهندسة", description="فحص الحدود والتداخل والوصول.",
            category="geometry", severity="hard", params=IntegrityParameters(),
        ),
        RuleDefinition(
            id="builtin.program", name="مطابقة برنامج الغرف",
            description="فحص الطوابق والاتجاه ومساحات الغرف الدنيا وأعدادها ومواقعها.",
            category="user", severity="hard", params=ProgramParameters(),
        ),
    ]
    for index, minimum in enumerate(requirements.min_room_counts, start=1):
        rules.append(RuleDefinition(
            id=f"builtin.room_count.{index}", name="الحد الأدنى لعدد الغرف",
            description="العدد الأدنى المحدد في متطلبات المشروع.",
            category="user", severity="hard",
            params=MinimumCountParameters(room_type=minimum.room_type, count=minimum.min_count),
        ))
    if budget_severity is not None:
        rules.append(RuleDefinition(
            id="builtin.budget", name="سقف الميزانية",
            description="مقارنة تقدير التكلفة بالميزانية بالعملة نفسها.",
            category="user", severity=budget_severity,
            params=MaximumCostParameters(amount=requirements.budget.amount, currency=requirements.budget.currency),
        ))
    return tuple(rules)


def numeric_check(
    rule: RuleDefinition, observed: Decimal, limit: Decimal, unit: str,
    comparison: Literal["minimum", "maximum"],
) -> RuleCheck:
    passed = observed >= limit if comparison == "minimum" else observed <= limit
    return RuleCheck(
        rule=rule, status=CheckStatus.PASSED if passed else CheckStatus.FAILED,
        measured=observed, required=limit, unit=unit,
        reason="القيمة ضمن الحد المطلوب." if passed else "القيمة خارج الحد المطلوب.",
    )


def procedural_check(rule: RuleDefinition, violations: set[str]) -> RuleCheck:
    return RuleCheck(
        rule=rule, status=CheckStatus.FAILED if violations else CheckStatus.PASSED,
        measured=Decimal(len(violations)), required=Decimal(0), unit="violations",
        reason=", ".join(sorted(violations)) if violations else "اجتاز الفحص.",
    )


def check_rule(
    rule: RuleDefinition, plan: BuildingPlan, requirements: ProjectRequirements,
    violations: set[str], measurements: RuleMeasurements,
) -> RuleCheck:
    scope = rule.scope
    if (
        not rule.active
        or (scope.building_types and requirements.building_type not in scope.building_types)
        or not scope.min_floors <= requirements.floor_count <= scope.max_floors
    ):
        return RuleCheck(rule=rule, status=CheckStatus.NOT_APPLICABLE, reason="القيد معطل أو خارج نطاق المشروع.")
    if rule.category == "yemeni_legal":
        return RuleCheck(
            rule=rule, status=CheckStatus.NOT_EVALUATED,
            reason="لا توجد حزمة رسمية مفعّلة وموثقة للقواعد اليمنية في هذا الإصدار.",
        )

    params = rule.params
    if isinstance(params, IntegrityParameters):
        return procedural_check(rule, violations - PROGRAM_ISSUES)
    if isinstance(params, ProgramParameters):
        return procedural_check(rule, violations & PROGRAM_ISSUES)
    if not plan.floors or violations - PROGRAM_ISSUES:
        return RuleCheck(
            rule=rule, status=CheckStatus.NOT_EVALUATED, reason="تلزم هندسة طوابق سليمة لهذا الفحص.",
        )
    if isinstance(params, MaximumFloorParameters):
        return numeric_check(rule, Decimal(len(plan.floors)), Decimal(params.count), "floors", "maximum")
    if isinstance(params, MaximumFootprintParameters):
        ground = next((floor for floor in plan.floors if floor.level == 0), None)
        if ground is None:
            return RuleCheck(rule=rule, status=CheckStatus.NOT_EVALUATED, reason="حدود الطابق الأرضي غير متوفرة.")
        ratio = ground.boundary.area_m2 / plan.site.area_m2
        return numeric_check(rule, ratio, params.ratio, "ratio", "maximum")
    if isinstance(params, MaximumFloorAreaRatioParameters):
        ratio = sum(floor.boundary.area_m2 for floor in plan.floors) / plan.site.area_m2
        return numeric_check(rule, ratio, params.ratio, "ratio", "maximum")
    if isinstance(params, MinimumSetbackParameters):
        cardinal = ("north", "east", "south", "west")
        relative = ("front", "left", "rear", "right")
        if params.side in relative:
            side = cardinal[(cardinal.index(plan.entrance_side) + relative.index(params.side)) % 4]
        elif requirements.site.main_facade is not None:
            side = params.side
        else:
            return RuleCheck(
                rule=rule, status=CheckStatus.NOT_EVALUATED, required=params.distance_m, unit="m",
                reason="يلزم اتجاه واجهة معلوم لاستخدام الجهات الجغرافية.",
            )
        setbacks = []
        for floor in plan.floors:
            boundary = floor.boundary
            distances = {
                "north": plan.site.top - boundary.top,
                "south": boundary.y - plan.site.y,
                "east": plan.site.right - boundary.right,
                "west": boundary.x - plan.site.x,
            }
            setbacks.append(distances[side])
        return numeric_check(rule, min(setbacks), params.distance_m, "m", "minimum")
    if isinstance(params, MaximumHeightParameters):
        if measurements.building_height_m is None:
            return RuleCheck(
                rule=rule, status=CheckStatus.NOT_EVALUATED, required=params.height_m, unit="m",
                reason="يلزم تحديد ارتفاع لكل طابق.",
            )
        return numeric_check(rule, measurements.building_height_m, params.height_m, "m", "maximum")
    if isinstance(params, MaximumCostParameters):
        if measurements.estimated_cost is None or params.currency != requirements.budget.currency:
            return RuleCheck(
                rule=rule, status=CheckStatus.NOT_EVALUATED, required=params.amount, unit=params.currency,
                reason="يلزم تقدير موثّق بالعملة نفسها.",
            )
        return numeric_check(rule, measurements.estimated_cost, params.amount, params.currency, "maximum")

    room_type = room_key(params.room_type) if params.room_type is not None else None
    rooms = [
        space for floor in plan.floors for space in floor.spaces
        if space.kind == "room" and (room_type is None or room_key(space.room_type or "") == room_type)
    ]
    if isinstance(params, MinimumCountParameters):
        return numeric_check(rule, Decimal(len(rooms)), Decimal(params.count), "rooms", "minimum")
    if not rooms:
        return RuleCheck(rule=rule, status=CheckStatus.NOT_APPLICABLE, reason="نوع الغرفة خارج الفراغات الموجودة.")
    if isinstance(params, MinimumAreaParameters):
        return numeric_check(rule, min(room.bounds.area_m2 for room in rooms), params.area_m2, "m2", "minimum")
    for_glazing = isinstance(params, MinimumGlazingParameters)
    ratios = measurements.glazing_ratios if for_glazing else measurements.openable_ratios
    if ratios is None or any(room.id not in ratios for room in rooms):
        return RuleCheck(
            rule=rule, status=CheckStatus.NOT_EVALUATED, required=params.ratio, unit="ratio",
            reason=(
                "يلزم تحديد أبعاد الزجاج."
                if for_glazing else "يلزم تحديد أبعاد الفتحات ونسبة الجزء القابل للفتح."
            ),
        )
    return numeric_check(rule, min(ratios[room.id] for room in rooms), params.ratio, "ratio", "minimum")


def validate_rule_catalog(rules: Sequence[RuleDefinition]) -> None:
    if any(rule.id.casefold().startswith("builtin.") for rule in rules):
        raise ValueError("Rule ID prefix builtin. is reserved")
    versions = {(rule.id, rule.version) for rule in rules}
    active_ids = [rule.id for rule in rules if rule.active]
    if len(versions) != len(rules) or len(set(active_ids)) != len(active_ids):
        raise ValueError("Supply distinct rule versions and at most one active version per rule")


def assess_constraints(
    plan: BuildingPlan, requirements: ProjectRequirements,
    rules: Sequence[RuleDefinition] = (), *, measurements: RuleMeasurements | None = None,
    budget_severity: Severity | None = None,
) -> ConstraintReport:
    validate_rule_catalog(rules)
    definitions = project_rules(requirements, budget_severity)
    measurements = measurements if measurements is not None else RuleMeasurements()
    violations = set(validate_plan(plan, requirements))
    return ConstraintReport(checks=tuple(
        check_rule(rule, plan, requirements, violations, measurements)
        for rule in (*definitions, *rules)
    ))
