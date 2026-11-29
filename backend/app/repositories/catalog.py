from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.engine.constraints.models import RuleDefinition
from app.models import ArchitecturalConstraint
from app.schemas.catalog import CatalogVersion


def latest_versions(db: Session, *, only_active: bool = False, offset: int = 0, limit: int | None = None):
    table = ArchitecturalConstraint
    latest = select(table.rule_id, func.max(table.version).label("version")).group_by(table.rule_id).subquery()
    query = select(table).join(latest, (table.rule_id == latest.c.rule_id) & (table.version == latest.c.version))
    if only_active:
        query = query.where(table.active.is_(True))
    return db.scalars(query.order_by(table.rule_id).offset(offset).limit(limit))


def versions(db: Session, rule_id: str, offset: int, limit: int):
    table = ArchitecturalConstraint
    return db.scalars(
        select(table).where(table.rule_id == rule_id).order_by(table.version.desc()).offset(offset).limit(limit),
    )


def current_version(db: Session, rule_id: str) -> ArchitecturalConstraint | None:
    return next(iter(versions(db, rule_id, 0, 1)), None)


def definition(row: ArchitecturalConstraint) -> RuleDefinition:
    return RuleDefinition.model_validate({**row.data, "id": row.rule_id, "version": row.version, "active": row.active})


def as_version(row: ArchitecturalConstraint) -> CatalogVersion:
    return CatalogVersion(**definition(row).model_dump(), created_at=row.created_at)


def add_version(db: Session, rule: RuleDefinition) -> ArchitecturalConstraint:
    row = ArchitecturalConstraint(
        rule_id=rule.id, version=rule.version, active=rule.active,
        data=rule.model_dump(mode="json", exclude={"id", "version", "active"}),
    )
    db.add(row)
    return row
