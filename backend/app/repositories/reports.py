from datetime import datetime
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, undefer

from app.models import ArchitecturalAlternative, GenerationRun, Project, Report
from app.repositories.generation import alternative_detail
from app.schemas.generation import AlternativeDetail
from app.schemas.requirements import ProjectRequirements


@dataclass(frozen=True)
class ReportSource:
    alternative: AlternativeDetail
    requirements: ProjectRequirements
    project_name: str
    name_from_snapshot: bool
    project_version: int
    run_summary: dict


def find_source(db: Session, alternative_id: UUID, owner_id: UUID) -> ReportSource | None:
    row = db.execute(
        select(ArchitecturalAlternative, GenerationRun, Project.name)
        .join(GenerationRun, GenerationRun.id == ArchitecturalAlternative.run_id)
        .join(Project, Project.id == GenerationRun.project_id)
        .where(ArchitecturalAlternative.id == alternative_id, Project.user_id == owner_id)
        .options(selectinload(ArchitecturalAlternative.evaluation))
    ).one_or_none()
    if row is None:
        return None
    alternative, run, current_name = row
    return ReportSource(
        alternative=alternative_detail(alternative, run.project_id),
        requirements=ProjectRequirements.model_validate(run.requirements),
        project_name=run.project_name or current_name,
        name_from_snapshot=run.project_name is not None,
        project_version=run.project_version,
        run_summary=run.summary,
    )


def list_reports(db: Session, alternative_id: UUID) -> list[Report]:
    return list(db.scalars(select(Report).where(Report.alternative_id == alternative_id).order_by(
        Report.created_at.desc(), Report.id,
    )))


def find_template(db: Session, alternative_id: UUID, version: str) -> Report | None:
    return db.scalar(select(Report).where(Report.alternative_id == alternative_id, Report.template_version == version))


def find_owned_pdf(db: Session, report_id: UUID, owner_id: UUID) -> Report | None:
    return db.scalar(
        select(Report)
        .join(ArchitecturalAlternative, Report.alternative_id == ArchitecturalAlternative.id)
        .join(GenerationRun, ArchitecturalAlternative.run_id == GenerationRun.id)
        .join(Project, GenerationRun.project_id == Project.id)
        .where(Report.id == report_id, Project.user_id == owner_id)
        .options(undefer(Report.pdf))
    )


def add_report(db: Session, alternative_id: UUID, version: str, data: bytes, created_at: datetime) -> Report:
    report = Report(
        alternative_id=alternative_id, template_version=version, pdf=data,
        checksum=sha256(data).hexdigest(), size=len(data), created_at=created_at,
    )
    db.add(report)
    return report
