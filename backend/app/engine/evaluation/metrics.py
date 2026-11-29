from collections import Counter, defaultdict
from collections.abc import Sequence
from decimal import Decimal

import numpy as np

from app.engine.constraints.checks import assess_constraints
from app.engine.constraints.models import CheckStatus, ConstraintReport, RuleDefinition, RuleMeasurements, Severity
from app.engine.evaluation.models import BudgetOutcome, Coverage, Evaluation, EvaluationInputs, Metric, RatioTargets
from app.engine.geometry.access import distances_from_entrance
from app.engine.geometry.models import BuildingPlan, Space
from app.schemas.requirements import ProjectRequirements, room_key


def estimate_cost(
    built_area: Decimal, requirements: ProjectRequirements, inputs: EvaluationInputs,
) -> tuple[Metric, Decimal | None]:
    rate = inputs.cost_rate
    currency = requirements.budget.currency
    if rate is None:
        return Metric(unit=currency, note="يلزم معامل تكلفة موثق لكل متر مربع."), None
    if rate.currency != currency:
        return Metric(unit=currency, note="عملة المعامل تختلف عن عملة الميزانية."), None

    value = rate.amount_per_m2 * built_area
    budget_ratio = value / requirements.budget.amount
    return Metric(
        value=value, unit=currency, score=1 / (1 + budget_ratio),
        note=f"تقدير المساحة المبنية × معامل التكلفة. المصدر: {rate.source}",
    ), budget_ratio


def weighted_average(values: list[Decimal], weights: list[Decimal]) -> Decimal:
    average = float(np.average([float(value) for value in values], weights=[float(weight) for weight in weights]))
    return Decimal(str(average))


def opening_ratio(
    rooms: list[Space], opening_areas: dict[str, Decimal], targets: RatioTargets, note: str,
) -> Metric:
    if not rooms:
        return Metric(unit="ratio", note="لا توجد غرف قابلة للتقييم.")
    room_areas = [room.bounds.area_m2 for room in rooms]
    ratios = [opening_areas.get(room.id, Decimal(0)) / area for room, area in zip(rooms, room_areas)]
    raw = sum(opening_areas.get(room.id, Decimal(0)) for room in rooms) / sum(room_areas)
    references = [targets.get(room.room_type or "") for room in rooms]
    if any(reference is None for reference in references):
        return Metric(value=raw, unit="ratio", note=f"{note} يلزم مرجع التطبيع لأنواع الغرف.")
    normalized = [min(Decimal(1), ratio / reference) for ratio, reference in zip(ratios, references)
                  if reference is not None]
    score = weighted_average(normalized, room_areas)
    return Metric(value=raw, unit="ratio", score=min(Decimal(1), score), note=note)


def opening_areas(
    plan: BuildingPlan, glazing_height: Decimal,
) -> tuple[dict[str, Decimal], dict[str, set[tuple[bool, Decimal]]]]:
    glazed: dict[str, Decimal] = defaultdict(Decimal)
    exterior: dict[str, set[tuple[bool, Decimal]]] = defaultdict(set)
    for floor in plan.floors:
        walls = {wall.id: wall for wall in floor.walls}
        for window in floor.windows:
            wall = walls.get(window.wall_id)
            if wall is None or not wall.exterior:
                continue
            glazed[window.room_id] += window.segment.length_m * glazing_height
            fixed = 1 if wall.segment.horizontal else 0
            exterior[window.room_id].add((wall.segment.horizontal, wall.segment.start[fixed]))
    return glazed, exterior


def opening_metrics(
    rooms: list[Space], glazed: dict[str, Decimal] | None, operable: dict[str, Decimal] | None,
    exterior: dict[str, set[tuple[bool, Decimal]]], inputs: EvaluationInputs,
) -> tuple[Metric, Metric, tuple[str, ...] | None]:
    if glazed is None:
        missing = Metric(unit="ratio", note="يلزم تحديد ارتفاع الزجاج لحساب مساحة الفتحات.")
        return missing, missing, None

    lighting = opening_ratio(
        rooms, glazed, inputs.lighting_targets,
        "مؤشر تقريبي لنسبة مساحة الزجاج الخارجي إلى مساحة الغرفة.",
    )
    if operable is None:
        return lighting, Metric(unit="ratio", note="يلزم تحديد نسبة الجزء القابل للفتح."), None

    ventilation = opening_ratio(
        rooms, operable, inputs.ventilation_targets,
        "مؤشر تقريبي لنسبة مساحة الفتحات القابلة للفتح إلى مساحة الغرفة.",
    )
    opposed = tuple(sorted(
        room_id for room_id, lines in exterior.items()
        if operable.get(room_id, Decimal(0)) > 0 and any(
            sum(horizontal == axis for horizontal, _ in lines) >= 2 for axis in (True, False)
        )
    ))
    return lighting, ventilation, opposed


def privacy_metric(plan: BuildingPlan, rooms: list[Space], inputs: EvaluationInputs) -> Metric:
    if inputs.private_room_types is None:
        return Metric(unit="edges", note="يلزم تحديد أنواع الغرف الخاصة.")
    private_types = {room_key(room_type) for room_type in inputs.private_room_types}
    private = [room for room in rooms if room_key(room.room_type or "") in private_types]
    if not private:
        return Metric(unit="edges", note="لا توجد غرف خاصة ضمن التصنيف المحدد.")

    distances = distances_from_entrance(plan)
    if any(room.id not in distances for room in private):
        return Metric(unit="edges", note="مسار الوصول غير مكتمل.")
    average = sum(Decimal(distances[room.id]) for room in private) / len(private)
    reference = inputs.privacy_reference_hops
    if reference is None:
        return Metric(value=average, unit="edges", note="يلزم مرجع لعدد الحواف لتطبيع الخصوصية.")
    return Metric(
        value=average, unit="edges", score=min(Decimal(1), average / reference),
        note="متوسط عدد حواف الأبواب والدرج من المدخل الخارجي إلى الغرف الخاصة.",
    )


def constraint_metric(report: ConstraintReport) -> tuple[Metric, Coverage]:
    counts = Counter(check.status for check in report.checks)
    decided = counts[CheckStatus.PASSED] + counts[CheckStatus.FAILED]
    applicable = decided + counts[CheckStatus.NOT_EVALUATED]
    ratio = Decimal(counts[CheckStatus.PASSED]) / decided if decided else None
    return Metric(
        value=ratio, unit="ratio", score=ratio, note="نسبة النجاح في الفحوص المحسومة.",
    ), Coverage(
        passed=counts[CheckStatus.PASSED], failed=counts[CheckStatus.FAILED],
        not_applicable=counts[CheckStatus.NOT_APPLICABLE], not_evaluated=counts[CheckStatus.NOT_EVALUATED],
        fraction=Decimal(decided) / applicable if applicable else None,
    )


def room_ratios(rooms: list[Space], areas: dict[str, Decimal] | None) -> dict[str, Decimal] | None:
    if areas is None:
        return None
    return {room.id: areas.get(room.id, Decimal(0)) / room.bounds.area_m2 for room in rooms}


def budget_outcome(
    estimated_cost: Decimal, requirements: ProjectRequirements, penalty_factor: Decimal,
) -> BudgetOutcome:
    target = requirements.budget.amount
    overrun = max(Decimal(0), estimated_cost - target)
    fraction = overrun / target
    penalty = penalty_factor * fraction**2
    return BudgetOutcome(
        target=target, currency=requirements.budget.currency,
        overrun_amount=overrun, overrun_percent=100 * fraction,
        penalty=penalty, penalized_cost_ratio=estimated_cost / target + penalty,
    )


def evaluate_plan(
    plan: BuildingPlan, requirements: ProjectRequirements, inputs: EvaluationInputs,
    rules: Sequence[RuleDefinition] = (), *, budget_severity: Severity | None = None,
    budget_penalty_factor: Decimal = Decimal(0),
) -> Evaluation:
    built_area = sum((floor.boundary.area_m2 for floor in plan.floors), start=Decimal(0))
    cost, budget_ratio = estimate_cost(built_area, requirements, inputs)
    rooms = [space for floor in plan.floors for space in floor.spaces if space.kind == "room"]
    glazed, exterior = (
        opening_areas(plan, inputs.glazing_height_m) if inputs.glazing_height_m is not None else (None, {})
    )
    operable = (
        {room_id: area * inputs.openable_fraction for room_id, area in glazed.items()}
        if glazed is not None and inputs.openable_fraction is not None else None
    )
    height = inputs.floor_heights_m
    measurements = RuleMeasurements(
        estimated_cost=cost.value,
        building_height_m=sum(height) if height is not None and len(height) == len(plan.floors) else None,
        glazing_ratios=room_ratios(rooms, glazed),
        openable_ratios=room_ratios(rooms, operable),
    )
    assessment = assess_constraints(
        plan, requirements, rules, measurements=measurements, budget_severity=budget_severity,
    )
    geometry_valid = assessment.checks[0].status == CheckStatus.PASSED and built_area > 0
    constraints, coverage = constraint_metric(assessment)
    budget = None
    if geometry_valid:
        if cost.value is not None:
            budget = budget_outcome(cost.value, requirements, budget_penalty_factor)
            if budget.penalty:
                cost = cost.model_copy(update={
                    "score": 1 / (1 + budget.penalized_cost_ratio),
                    "note": f"{cost.note} أضيفت عقوبة تجاوز الميزانية إلى الدرجة.",
                })
        ratio = sum(room.bounds.area_m2 for room in rooms) / built_area
        space = Metric(value=ratio, unit="ratio", score=ratio, note="مساحات الغرف ÷ مساحات الطوابق.")
        lighting, ventilation, opposed = opening_metrics(rooms, glazed, operable, exterior, inputs)
        privacy = privacy_metric(plan, rooms, inputs)
    else:
        note = "تحتاج الهندسة إلى تصحيح قبل تقييم المؤشر."
        space = lighting = ventilation = Metric(unit="ratio", note=note)
        privacy = Metric(unit="edges", note=note)
        cost = Metric(unit=requirements.budget.currency, note=note)
        budget_ratio = opposed = None
    return Evaluation(
        space_utilization=space, estimated_cost=cost, natural_lighting=lighting,
        ventilation=ventilation, privacy=privacy, constraint_satisfaction=constraints,
        cost_to_budget=budget_ratio, budget=budget, opposite_opening_rooms=opposed, constraint_coverage=coverage,
        assessment=assessment,
    )
