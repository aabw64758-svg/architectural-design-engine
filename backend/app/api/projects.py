from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.errors import DATA_RESPONSES
from app.auth.dependencies import SignedIn
from app.database.session import Database
from app.models import Project
from app.repositories.projects import get_project, list_projects
from app.schemas.errors import ErrorResponse
from app.schemas.projects import ProjectDraft, ProjectUpdate, ProjectView
from app.schemas.requirements import ProjectRequirements


router = APIRouter(prefix="/projects", tags=["projects"], responses=DATA_RESPONSES)


def owned_project(
    db: Database, identity: SignedIn, project_id: UUID, *, for_update: bool = False,
) -> Project:
    project = get_project(db, identity.user.id, project_id, for_update=for_update)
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
    if data.requirements is not None:
        project.requirements = data.requirements.model_dump(mode="json", exclude_computed_fields=True)
    db.add(project)
    db.flush()
    result = ProjectView.model_validate(project)
    db.commit()
    return result


@router.get("/{project_id}")
def project_detail(project_id: UUID, db: Database, identity: SignedIn) -> ProjectView:
    return ProjectView.model_validate(owned_project(db, identity, project_id))


@router.patch(
    "/{project_id}",
    responses={409: {"model": ErrorResponse, "description": "Project version has changed"}},
)
def update_project(
    project_id: UUID, data: ProjectUpdate, db: Database, identity: SignedIn,
) -> ProjectView:
    project = owned_project(db, identity, project_id, for_update=True)
    if data.expected_version is not None and data.expected_version != project.version:
        raise HTTPException(
            status_code=409,
            detail="تغيّر المشروع منذ فتحه. أعد تحميله قبل حفظ التعديلات.",
        )

    if data.name is not None:
        project.name = data.name
    if data.requirements is not None:
        current = (
            ProjectRequirements.model_validate(project.requirements)
            if project.requirements is not None
            else None
        )
        if data.requirements != current:
            project.requirements = data.requirements.model_dump(mode="json", exclude_computed_fields=True)

    if db.is_modified(project):
        project.version += 1
    db.flush()
    result = ProjectView.model_validate(project)
    db.commit()
    return result
