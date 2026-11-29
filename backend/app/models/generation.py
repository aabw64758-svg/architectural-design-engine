from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class GenerationRun(Base):
    __tablename__ = "generation_runs"
    __table_args__ = (
        UniqueConstraint("project_id", "project_version", "request_key", name="uq_generation_request"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    project_version: Mapped[int]
    project_name: Mapped[str | None] = mapped_column(String(120))
    request_key: Mapped[str] = mapped_column(String(64))
    requirements: Mapped[dict[str, Any]] = mapped_column(JSONB)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    alternatives: Mapped[list["ArchitecturalAlternative"]] = relationship(
        cascade="all, delete-orphan", order_by="ArchitecturalAlternative.position",
    )


class ArchitecturalAlternative(Base):
    __tablename__ = "architectural_alternatives"
    __table_args__ = (
        UniqueConstraint("run_id", "fingerprint", name="uq_alternative_run_fingerprint"),
        UniqueConstraint("run_id", "position", name="uq_alternative_run_position"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("generation_runs.id", ondelete="CASCADE"), index=True)
    position: Mapped[int]
    fingerprint: Mapped[str] = mapped_column(String(64))
    geometry: Mapped[dict[str, Any]] = mapped_column(JSONB)
    objectives: Mapped[dict[str, float]] = mapped_column(JSONB)
    evaluation: Mapped["AlternativeEvaluation"] = relationship(cascade="all, delete-orphan")


class AlternativeEvaluation(Base):
    __tablename__ = "evaluations"

    alternative_id: Mapped[UUID] = mapped_column(
        ForeignKey("architectural_alternatives.id", ondelete="CASCADE"), primary_key=True,
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
