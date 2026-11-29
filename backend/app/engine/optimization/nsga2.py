from decimal import Decimal
from time import perf_counter

import numpy as np
from numpy.typing import NDArray
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import ElementwiseProblem
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.survival.rank_and_crowding.metrics import calc_crowding_distance
from pymoo.optimize import minimize

from app.engine.constraints.models import CheckStatus
from app.engine.evaluation.batch import AssessmentConfig
from app.engine.evaluation.metrics import evaluate_plan
from app.engine.evaluation.models import Evaluation
from app.engine.generation.layout import GenerationIssue, GenerationSettings, layout_fingerprint, prepare_layout
from app.engine.optimization.chromosome import LayoutDecoder, LayoutSampling, UnitIntervalRepair
from app.engine.optimization.models import Objective, OptimizationIssue, OptimizationResult, OptimizationSettings, OptimizedAlternative
from app.engine.ranking.weighted import rank_alternatives
from app.schemas.requirements import ProjectRequirements, room_key


def objective_names(
    requirements: ProjectRequirements, assessment: AssessmentConfig,
) -> tuple[tuple[Objective, ...], tuple[Objective, ...]]:
    inputs = assessment.evaluation
    room_types = {room_key(room.room_type) for room in requirements.rooms}
    has_glazing = inputs.glazing_height_m is not None
    private_types = {room_key(value) for value in inputs.private_room_types or ()}
    availability = (
        ("natural_lighting", has_glazing and all(inputs.lighting_targets.get(key) is not None for key in room_types)),
        ("ventilation", has_glazing and inputs.openable_fraction is not None
         and all(inputs.ventilation_targets.get(key) is not None for key in room_types)),
        ("privacy", bool(room_types & private_types) and inputs.privacy_reference_hops is not None),
    )
    return (
        ("space_utilization", "penalized_cost", *(name for name, ready in availability if ready)),
        tuple(name for name, ready in availability if not ready),
    )


def objective_values(evaluation: Evaluation, names: tuple[Objective, ...]) -> NDArray[np.float64]:
    values = []
    for name in names:
        if name == "penalized_cost":
            values.append(float(evaluation.budget.penalized_cost_ratio))
        else:
            values.append(float(1 - getattr(evaluation, name).score))
    return np.asarray(values, dtype=float)


def hard_violation(evaluation: Evaluation) -> float:
    magnitude = Decimal(0)
    for check in evaluation.assessment.checks:
        if check.rule.severity != "hard":
            continue
        if check.status == CheckStatus.NOT_EVALUATED:
            magnitude += 1
        elif check.status == CheckStatus.FAILED:
            if check.measured is not None and check.required is not None:
                magnitude += abs(check.measured - check.required) / max(abs(check.required), Decimal(1))
            else:
                magnitude += 1
    return max(1e-9, float(magnitude)) if not evaluation.assessment.eligible else 0.0


def dominates(a: NDArray[np.float64], b: NDArray[np.float64]) -> bool:
    return bool(np.all(a <= b) and np.any(a < b))


class DeadlineReached(Exception):
    pass


class ResidentialProblem(ElementwiseProblem):
    def __init__(
        self, decoder: LayoutDecoder, requirements: ProjectRequirements, assessment: AssessmentConfig,
        settings: OptimizationSettings, names: tuple[Objective, ...],
    ) -> None:
        super().__init__(n_var=decoder.size, n_obj=len(names), n_ieq_constr=1, xl=0.0, xu=1.0)
        self.decoder = decoder
        self.requirements = requirements
        self.assessment = assessment
        self.settings = settings
        self.names = names
        self.deadline = perf_counter() + settings.max_seconds if settings.max_seconds is not None else None
        self.archive: dict[str, tuple[NDArray[np.float64], OptimizedAlternative]] = {}
        self.cache: dict[str, tuple[NDArray[np.float64], float]] = {}
        self.evaluations = 0
        self.placement_rejections = 0
        self.hard_rejections = 0

    def _evaluate(self, genes, out, *args, **kwargs):
        if self.deadline is not None and perf_counter() >= self.deadline:
            raise DeadlineReached()

        self.evaluations += 1
        plan = self.decoder.decode(genes)
        if plan is None:
            self.placement_rejections += 1
            out["F"] = np.ones(self.n_obj)
            out["G"] = [1.0]
            return

        fingerprint = layout_fingerprint(plan)
        if fingerprint in self.cache:
            scores, violation = self.cache[fingerprint]
        else:
            evaluation = evaluate_plan(
                plan, self.requirements, self.assessment.evaluation, self.assessment.rules,
                budget_severity=self.assessment.budget_severity,
                budget_penalty_factor=self.settings.budget_penalty_factor,
            )
            violation = hard_violation(evaluation)
            scores = np.ones(self.n_obj) if violation else objective_values(evaluation, self.names)
            self.cache[fingerprint] = scores, violation
            if not violation:
                self.record(fingerprint, scores, plan, evaluation)

        if violation:
            self.hard_rejections += 1
        out["F"] = scores
        out["G"] = [violation]

    def record(self, fingerprint, scores, plan, evaluation) -> None:
        if any(dominates(values, scores) for values, _ in self.archive.values()):
            return
        dominated = [key for key, (values, _) in self.archive.items() if dominates(scores, values)]
        for key in dominated:
            del self.archive[key]
        self.archive[fingerprint] = scores, OptimizedAlternative(
            alternative_id=fingerprint, plan=plan, evaluation=evaluation,
            objectives=dict(zip(self.names, map(float, scores), strict=True)),
        )

    def select(self, requested: int) -> tuple[OptimizedAlternative, ...]:
        rows = sorted(self.archive.values(), key=lambda row: row[1].alternative_id)
        if len(rows) > requested:
            distances = calc_crowding_distance(np.stack([values for values, _ in rows]))
            indices = sorted(range(len(rows)), key=lambda index: (-distances[index], rows[index][1].alternative_id))
            rows = [rows[index] for index in indices[:requested]]
        return tuple(alternative for _, alternative in rows)


def optimize_layouts(
    requirements: ProjectRequirements, geometry: GenerationSettings, assessment: AssessmentConfig,
    settings: OptimizationSettings | None = None,
) -> OptimizationResult:
    settings = settings if settings is not None else OptimizationSettings()
    assessment = assessment.model_copy(update={"budget_severity": "hard" if settings.budget_mode == "hard" else None})
    names, unavailable = objective_names(requirements, assessment)
    result = OptimizationResult(
        geometry_settings=geometry, settings=settings, assessment=assessment,
        objectives=names, unavailable_objectives=unavailable,
    )
    rate = assessment.evaluation.cost_rate
    if rate is None or rate.currency != requirements.budget.currency:
        return result.model_copy(update={"issue": OptimizationIssue(
            code="missing_cost_rate", message="يتطلب تحسين التكلفة معاملًا صريحًا بعملة ميزانية المشروع.",
        )})

    context = prepare_layout(requirements, geometry)
    if isinstance(context, GenerationIssue):
        return result.model_copy(update={"issue": context})

    problem = ResidentialProblem(LayoutDecoder(context, geometry), requirements, assessment, settings, names)
    algorithm = NSGA2(
        pop_size=settings.population_size,
        sampling=LayoutSampling(),
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(eta=20),
        repair=UnitIntervalRepair(),
        eliminate_duplicates=True,
    )
    timed_out = False
    try:
        minimize(problem, algorithm, ("n_gen", settings.generations), seed=geometry.seed, verbose=False)
    except DeadlineReached:
        timed_out = True

    alternatives = problem.select(geometry.requested)
    issue = None
    if timed_out:
        issue = OptimizationIssue(
            code="time_limit", message="انتهى الحد الزمني للبحث. تعرض النتائج البدائل المتاحة من الجبهة المكتشفة.",
        )
    elif not alternatives:
        issue = OptimizationIssue(
            code="no_feasible_alternatives",
            message="لم يجد البحث مخططًا يحقق القيود الإلزامية. راجع القيود وسقف الميزانية إن كان مفعّلًا.",
        )
    elif len(alternatives) < geometry.requested:
        issue = OptimizationIssue(
            code="partial_front",
            message=f"تضم الجبهة المكتشفة {len(alternatives)} بديلًا مختلفًا من {geometry.requested} مطلوبة.",
        )

    weights = assessment.ranking
    ranking = None if weights is None else rank_alternatives(
        {alternative.alternative_id: alternative.evaluation for alternative in alternatives}, weights,
    )
    return result.model_copy(update={
        "evaluations": problem.evaluations, "placement_rejections": problem.placement_rejections,
        "hard_rejections": problem.hard_rejections, "pareto_front_size": len(problem.archive),
        "alternatives": alternatives, "ranking": ranking, "issue": issue,
    })
