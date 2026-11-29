from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, LargeBinary, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("alternative_id", "template_version", name="uq_report_template"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    alternative_id: Mapped[UUID] = mapped_column(
        ForeignKey("architectural_alternatives.id", ondelete="CASCADE"), index=True,
    )
    template_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    pdf: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    checksum: Mapped[str] = mapped_column(String(64))
    size: Mapped[int]


class ArchitecturalConstraint(Base):
    __tablename__ = "architectural_constraints"

    rule_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    active: Mapped[bool]
    data: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConstraintCheckResult(Base):
    __tablename__ = "constraint_check_results"
    __table_args__ = (ForeignKeyConstraint(
        ["rule_id", "rule_version"], ["architectural_constraints.rule_id", "architectural_constraints.version"],
    ),)

    alternative_id: Mapped[UUID] = mapped_column(
        ForeignKey("architectural_alternatives.id", ondelete="CASCADE"), primary_key=True,
    )
    rule_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    rule_version: Mapped[int] = mapped_column(primary_key=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB)
