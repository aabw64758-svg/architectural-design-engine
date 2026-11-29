import unicodedata
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.requirements import ProjectRequirements


def check_project_name(name: str) -> str:
    if any(unicodedata.category(character) in {"Cc", "Cs"} for character in name):
        raise ValueError("Project names must contain only printable text")
    return name


ProjectName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    AfterValidator(check_project_name),
]


class ProjectDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ProjectName
    requirements: ProjectRequirements | None = None


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ProjectName | None = None
    requirements: ProjectRequirements | None = None
    expected_version: int | None = Field(default=None, strict=True, ge=1)

    @model_validator(mode="after")
    def check_update(self) -> "ProjectUpdate":
        if ("name" in self.model_fields_set and self.name is None) or (
            "requirements" in self.model_fields_set and self.requirements is None
        ):
            raise PydanticCustomError(
                "requirements_update_null",
                "أرسل اسمًا أو متطلبات كاملة للحقول التي تريد تعديلها.",
            )
        if self.name is None and self.requirements is None:
            raise PydanticCustomError(
                "requirements_update_empty",
                "أرسل اسم المشروع أو متطلباته لتحديث المسودة.",
            )
        if self.requirements is not None and self.expected_version is None:
            raise PydanticCustomError(
                "requirements_version_required",
                "أرسل إصدار المشروع الحالي (expected_version) عند تعديل المتطلبات.",
            )
        return self


class ProjectView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    created_at: datetime
    updated_at: datetime
    version: int
    requirements: ProjectRequirements | None
