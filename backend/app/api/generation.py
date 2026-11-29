from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError

from app.api.errors import DATA_RESPONSES
from app.api.projects import owned_project
from app.auth.dependencies import SignedIn
from app.engine.constraints.checks import validate_rule_catalog
from app.engine.constraints.models import ConstraintReport
from app.engine.evaluation.models import Evaluation
from app.database.session import Database
from app.repositories import catalog
from app.repositories.generation import (
    add_run, detail, find_owned_alternative, find_run, find_run_by_request, link_catalog_checks, list_alternatives, list_runs,
)
from app.schemas.errors import ErrorResponse
from app.schemas.generation import AlternativeDetail, GenerationDetail, GenerationRequest, GenerationSummary
from app.schemas.requirements import ProjectRequirements
from app.services.generation import request_key


router = APIRouter(tags=["generation"], responses=DATA_RESPONSES)


@router.post(
    "/projects/{project_id}/generate", status_code=201,
    responses={
        200: {"model": GenerationDetail, "description": "Identical generation already saved"},
        409: {"model": ErrorResponse, "description": "Project requirements missing or revision changed"},
        429: {"model": ErrorResponse, "description": "Generation rate limit or workers busy"},
    },
)
def generate(
    project_id: UUID, data: GenerationRequest, request: Request, response: Response,
    db: Database, identity: SignedIn,
) -> GenerationDetail:
    project = owned_project(db, identity, project_id)
    if project.version != data.expected_version or project.requirements is None:
        raise HTTPException(status_code=409, detail="أعد تحميل المشروع وتأكد من حفظ متطلباته قبل التوليد.")

    project_name = project.name
    requirements_snapshot = project.requirements
    requirements = ProjectRequirements.model_validate(requirements_snapshot)
    rate = data.assessment.evaluation.cost_rate
    if rate is None or rate.currency != requirements.budget.currency:
        raise RequestValidationError([{
            "loc": ("body", "assessment", "evaluation", "cost_rate"),
            "type": "requirements_cost_rate_currency",
            "msg": "أدخل معامل التكلفة بعملة ميزانية المشروع.",
        }])

    if data.optimization.max_seconds is None:
        data = data.model_copy(update={
            "optimization": data.optimization.model_copy(update={"max_seconds": 40.0}),
        })
    managed = tuple(catalog.definition(row) for row in catalog.latest_versions(db, only_active=True))
    rules = (*data.assessment.rules, *managed)
    try:
        validate_rule_catalog(rules)
    except ValueError:
        raise RequestValidationError([{
            "loc": ("body", "assessment", "rules"),
            "type": "requirements_catalog_rule_conflict",
            "msg": "تتعارض معرفات قيود الطلب مع قاعدة قيود نشطة.",
        }]) from None
    data = data.model_copy(update={"assessment": data.assessment.model_copy(update={"rules": rules})})
    key = request_key(data)
    owner_id = identity.user.id
    cached = find_run_by_request(db, project_id, data.expected_version, key)
    if cached is not None:
        response.status_code = 200
        return detail(cached)

    # Release the database transaction while the CPU worker evaluates candidates.
    db.rollback()
    result = request.app.state.generation_worker.run(
        str(owner_id), requirements, data.geometry, data.assessment, data.optimization,
    )
    owned_project(db, identity, project_id)
    run = add_run(db, project_id, data.expected_version, key, requirements_snapshot, result, project_name)
    try:
        db.flush()
        link_catalog_checks(db, run, result, {(rule.id, rule.version) for rule in managed})
        output = detail(run)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) != "uq_generation_request":
            raise
        cached = find_run_by_request(db, project_id, data.expected_version, key)
        if cached is None:
            raise
        response.status_code = 200
        return detail(cached)
    return output


@router.get("/projects/{project_id}/generations")
def generation_history(
    project_id: UUID, db: Database, identity: SignedIn,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[GenerationSummary]:
    owned_project(db, identity, project_id)
    return list_runs(db, project_id, offset, limit)


@router.get("/projects/{project_id}/generations/{run_id}")
def generation_detail(project_id: UUID, run_id: UUID, db: Database, identity: SignedIn) -> GenerationDetail:
    owned_project(db, identity, project_id)
    run = find_run(db, project_id, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="عملية التوليد غير موجودة.")
    return detail(run)


@router.get("/projects/{project_id}/alternatives")
def project_alternatives(
    project_id: UUID, db: Database, identity: SignedIn, generation_id: UUID | None = None,
) -> list[AlternativeDetail]:
    owned_project(db, identity, project_id)
    run = find_run(db, project_id, generation_id)
    if run is None:
        if generation_id is not None:
            raise HTTPException(status_code=404, detail="عملية التوليد غير موجودة.")
        return []
    return list_alternatives(run)


def owned_alternative(alternative_id: UUID, db: Database, identity: SignedIn) -> AlternativeDetail:
    result = find_owned_alternative(db, alternative_id, identity.user.id)
    if result is None:
        raise HTTPException(status_code=404, detail="البديل غير موجود.")
    return result


@router.get("/alternatives/{alternative_id}")
def alternative(alternative_id: UUID, db: Database, identity: SignedIn) -> AlternativeDetail:
    return owned_alternative(alternative_id, db, identity)


@router.get("/alternatives/{alternative_id}/evaluation")
def alternative_evaluation(alternative_id: UUID, db: Database, identity: SignedIn) -> Evaluation:
    return owned_alternative(alternative_id, db, identity).evaluation


@router.get("/alternatives/{alternative_id}/constraints")
def alternative_constraints(alternative_id: UUID, db: Database, identity: SignedIn) -> ConstraintReport:
    return owned_alternative(alternative_id, db, identity).evaluation.assessment
