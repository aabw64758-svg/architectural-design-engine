from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.engine.evaluation.batch import AssessmentConfig
from app.engine.generation.layout import GenerationSettings
from app.engine.optimization.models import OptimizationResult, OptimizationSettings, OptimizedAlternative
from app.schemas.requirements import ProjectRequirements


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: Annotated[int, Field(strict=True, ge=1)]
    geometry: GenerationSettings = Field(default_factory=GenerationSettings)
    assessment: AssessmentConfig
    optimization: OptimizationSettings = Field(default_factory=OptimizationSettings)


class GenerationSummary(BaseModel):
    id: UUID
    project_id: UUID
    project_version: int
    created_at: datetime
    alternative_count: int


class GenerationDetail(GenerationSummary):
    requirements: ProjectRequirements
    result: OptimizationResult
    alternative_ids: dict[str, UUID]


class AlternativeDetail(OptimizedAlternative):
    id: UUID
    project_id: UUID
    generation_id: UUID
