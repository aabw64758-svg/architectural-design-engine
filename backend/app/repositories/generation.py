from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.engine.optimization.models import OptimizationResult
from app.models import AlternativeEvaluation, ArchitecturalAlternative, ConstraintCheckResult, GenerationRun, Project
from app.schemas.generation import AlternativeDetail, GenerationDetail, GenerationSummary


def run_query():
    return select(GenerationRun).options(
        selectinload(GenerationRun.alternatives).selectinload(ArchitecturalAlternative.evaluation),
    )


def find_run_by_request(db: Session, project_id: UUID, version: int, key: str) -> GenerationRun | None:
    return db.scalar(run_query().where(
        GenerationRun.project_id == project_id,
        GenerationRun.project_version == version,
        GenerationRun.request_key == key,
    ))


def find_run(db: Session, project_id: UUID, run_id: UUID | None = None) -> GenerationRun | None:
    statement = run_query().where(GenerationRun.project_id == project_id)
    if run_id is not None:
        statement = statement.where(GenerationRun.id == run_id)
    return db.scalar(statement.order_by(GenerationRun.created_at.desc(), GenerationRun.id).limit(1))


def list_runs(db: Session, project_id: UUID, offset: int, limit: int) -> list[GenerationSummary]:
    count = (
        select(func.count(ArchitecturalAlternative.id))
        .where(ArchitecturalAlternative.run_id == GenerationRun.id)
        .scalar_subquery()
    )
    statement = (
        select(
            GenerationRun.id, GenerationRun.project_id, GenerationRun.project_version,
            GenerationRun.created_at, count.label("alternative_count"),
        )
        .where(GenerationRun.project_id == project_id)
        .order_by(GenerationRun.created_at.desc(), GenerationRun.id)
        .offset(offset)
        .limit(limit)
    )
    return [GenerationSummary.model_validate(row) for row in db.execute(statement).mappings()]


def add_run(
    db: Session, project_id: UUID, version: int, key: str, requirements: dict, result: OptimizationResult,
    project_name: str,
) -> GenerationRun:
    run = GenerationRun(
        project_id=project_id, project_version=version, request_key=key, requirements=requirements,
        project_name=project_name,
        summary=result.model_dump(mode="json", exclude={"alternatives"}, exclude_computed_fields=True),
        alternatives=[
            ArchitecturalAlternative(
                position=position, fingerprint=alternative.alternative_id, objectives=alternative.objectives,
                geometry=alternative.plan.model_dump(mode="json", exclude_computed_fields=True),
                evaluation=AlternativeEvaluation(
                    data=alternative.evaluation.model_dump(mode="json", exclude_computed_fields=True),
                ),
            )
            for position, alternative in enumerate(result.alternatives, start=1)
        ],
    )
    db.add(run)
    return run


def link_catalog_checks(
    db: Session, run: GenerationRun, result: OptimizationResult, catalog_versions: set[tuple[str, int]],
) -> None:
    for saved, alternative in zip(run.alternatives, result.alternatives, strict=True):
        for check in alternative.evaluation.assessment.checks:
            key = (check.rule.id, check.rule.version)
            if key in catalog_versions:
                db.add(ConstraintCheckResult(
                    alternative_id=saved.id, rule_id=key[0], rule_version=key[1],
                    result=check.model_dump(mode="json", exclude={"rule"}),
                ))


def detail(run: GenerationRun) -> GenerationDetail:
    result = OptimizationResult.model_validate({
        **run.summary,
        "alternatives": [
            {
                "alternative_id": alternative.fingerprint, "plan": alternative.geometry,
                "evaluation": alternative.evaluation.data, "objectives": alternative.objectives,
            }
            for alternative in run.alternatives
        ],
    })
    return GenerationDetail(
        id=run.id, project_id=run.project_id, project_version=run.project_version,
        created_at=run.created_at, alternative_count=len(run.alternatives), requirements=run.requirements,
        result=result, alternative_ids={alternative.fingerprint: alternative.id for alternative in run.alternatives},
    )


def list_alternatives(run: GenerationRun) -> list[AlternativeDetail]:
    return [alternative_detail(alternative, run.project_id) for alternative in run.alternatives]


def alternative_detail(alternative: ArchitecturalAlternative, project_id: UUID) -> AlternativeDetail:
    return AlternativeDetail(
        id=alternative.id, project_id=project_id, generation_id=alternative.run_id,
        alternative_id=alternative.fingerprint, plan=alternative.geometry,
        evaluation=alternative.evaluation.data, objectives=alternative.objectives,
    )


def find_owned_alternative(db: Session, alternative_id: UUID, owner_id: UUID) -> AlternativeDetail | None:
    row = db.execute(
        select(ArchitecturalAlternative, GenerationRun.project_id)
        .join(GenerationRun, GenerationRun.id == ArchitecturalAlternative.run_id)
        .join(Project, Project.id == GenerationRun.project_id)
        .where(ArchitecturalAlternative.id == alternative_id, Project.user_id == owner_id)
        .options(selectinload(ArchitecturalAlternative.evaluation))
    ).one_or_none()
    return None if row is None else alternative_detail(*row)
