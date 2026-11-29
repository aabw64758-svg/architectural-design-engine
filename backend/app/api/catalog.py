from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import IntegrityError

from app.api.errors import DATA_RESPONSES
from app.auth.dependencies import require_admin
from app.database.session import Database
from app.engine.constraints.models import RuleDefinition, RuleId
from app.repositories import catalog
from app.schemas.catalog import CatalogCreate, CatalogReplace, CatalogVersion


router = APIRouter(
    prefix="/admin/constraints", tags=["admin constraints"],
    dependencies=[Depends(require_admin)], responses=DATA_RESPONSES,
)


def append_version(db: Database, rule: RuleDefinition) -> CatalogVersion:
    row = catalog.add_version(db, rule)
    try:
        db.flush()
        saved = catalog.as_version(row)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if getattr(getattr(error.orig, "diag", None), "constraint_name", None) != "architectural_constraints_pkey":
            raise
        raise HTTPException(status_code=409, detail="المعرّف مستخدم أو تغيّر الإصدار. أعد تحميل القائمة.") from None
    return saved


def check_version(db: Database, rule_id: str, expected: int) -> RuleDefinition:
    row = catalog.current_version(db, rule_id)
    if row is None:
        raise HTTPException(status_code=404, detail="القيد غير موجود.")
    if row.version != expected:
        raise HTTPException(status_code=409, detail="تغيّر إصدار القيد. أعد تحميل القائمة.")
    return catalog.definition(row)


@router.get("")
def list_constraints(
    db: Database, offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[CatalogVersion]:
    return [catalog.as_version(row) for row in catalog.latest_versions(db, offset=offset, limit=limit)]


@router.post("", status_code=201)
def create_constraint(data: CatalogCreate, db: Database) -> CatalogVersion:
    return append_version(db, data.definition(data.id, 1))


@router.get("/{rule_id}/versions")
def constraint_history(
    rule_id: RuleId, db: Database,
    offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[CatalogVersion]:
    if catalog.current_version(db, rule_id) is None:
        raise HTTPException(status_code=404, detail="القيد غير موجود.")
    return [catalog.as_version(row) for row in catalog.versions(db, rule_id, offset, limit)]


@router.patch("/{rule_id}")
def replace_constraint(rule_id: RuleId, data: CatalogReplace, db: Database) -> CatalogVersion:
    current = check_version(db, rule_id, data.expected_version)
    return append_version(db, data.definition.definition(rule_id, current.version + 1))


@router.delete("/{rule_id}", status_code=204)
def deactivate_constraint(rule_id: RuleId, expected_version: Annotated[int, Query(ge=1)], db: Database) -> Response:
    current = check_version(db, rule_id, expected_version)
    if current.active:
        append_version(db, current.model_copy(update={"active": False, "version": current.version + 1}))
    return Response(status_code=204)
