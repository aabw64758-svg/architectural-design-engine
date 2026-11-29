from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.errors import DATA_RESPONSES
from app.auth.dependencies import SignedIn
from app.database.session import Database
from app.models import Project
from app.repositories.projects import get_project, list_projects
from app.schemas.projects import ProjectDraft, ProjectView


router = APIRouter(prefix="/projects", tags=["projects"], responses=DATA_RESPONSES)


def owned_project(db: Database, identity: SignedIn, project_id: UUID) -> Project:
    project = get_project(db, identity.user.id, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="المشروع غير موجود.")
    return project


@router.get("")
def projects(
    db: Database,
    identity: SignedIn,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[ProjectView]:
    return [
        ProjectView.model_validate(project)
        for project in list_projects(db, identity.user.id, offset, limit)
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectDraft, db: Database, identity: SignedIn) -> ProjectView:
    project = Project(name=data.name, user_id=identity.user.id)
    db.add(project)
    db.commit()
    return ProjectView.model_validate(project)


@router.get("/{project_id}")
def project_detail(project_id: UUID, db: Database, identity: SignedIn) -> ProjectView:
    return ProjectView.model_validate(owned_project(db, identity, project_id))


@router.patch("/{project_id}")
def rename_project(
    project_id: UUID, data: ProjectDraft, db: Database, identity: SignedIn,
) -> ProjectView:
    project = owned_project(db, identity, project_id)
    project.name = data.name
    db.commit()
    return ProjectView.model_validate(project)
