from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project


def list_projects(db: Session, user_id: UUID, offset: int, limit: int) -> list[Project]:
    statement = (
        select(Project)
        .where(Project.user_id == user_id)
        .order_by(Project.created_at.desc(), Project.id)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement))


def get_project(db: Session, user_id: UUID, project_id: UUID) -> Project | None:
    return db.scalar(select(Project).where(Project.id == project_id, Project.user_id == user_id))
