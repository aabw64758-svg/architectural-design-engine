from datetime import datetime
from typing import Literal

from pydantic import AnyHttpUrl, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.engine.constraints.models import Parameters, PolicyModel, RuleDefinition, RuleId, RuleScope, Severity, Text


class CatalogFields(PolicyModel):
    name: Text
    description: Text
    category: Literal["geometry", "experimental", "yemeni_legal"]
    severity: Severity
    params: Parameters
    scope: RuleScope = Field(default_factory=RuleScope)
    active: bool = False
    legal_source: AnyHttpUrl | None = None
    article_reference: Text | None = None

    @model_validator(mode="after")
    def check_catalog_policy(self) -> "CatalogFields":
        if self.category == "yemeni_legal" and self.active:
            raise PydanticCustomError(
                "requirements_catalog_legal_draft",
                "يمكن حفظ القيد القانوني مسودة معطلة حتى مراجعة النص الرسمي وشروط انطباقه.",
            )
        if self.params.kind in ("geometry_integrity", "room_program"):
            raise PydanticCustomError(
                "requirements_catalog_builtin",
                "فحص الهندسة وبرنامج الغرف من الفحوص المدمجة في المحرك.",
            )
        return self

    def definition(self, rule_id: str, version: int) -> RuleDefinition:
        return RuleDefinition(id=rule_id, version=version, **self.model_dump(exclude={"id"}))


class CatalogCreate(CatalogFields):
    id: RuleId

    @field_validator("id")
    @classmethod
    def check_id(cls, value: str) -> str:
        if value.casefold().startswith("builtin."):
            raise PydanticCustomError("requirements_catalog_reserved_id", "بادئة المعرّف هذه محجوزة للمحرك.")
        return value


class CatalogReplace(PolicyModel):
    expected_version: int = Field(strict=True, ge=1)
    definition: CatalogFields


class CatalogVersion(RuleDefinition):
    created_at: datetime
