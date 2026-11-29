import re
import unicodedata
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)


def normalize_username(value: str) -> str:
    username = unicodedata.normalize("NFKC", value).strip().casefold()
    if not re.fullmatch(r"[\w.-]{3,64}", username) or not username[0].isalnum():
        raise ValueError("Username must begin with a letter or digit and contain 3–64 characters")
    return username


Username = Annotated[str, StringConstraints(max_length=128), AfterValidator(normalize_username)]


class AccountCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    password: SecretStr = Field(min_length=12, max_length=128)


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    password: SecretStr = Field(min_length=1, max_length=128)


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username | None = None
    is_active: bool | None = Field(default=None, strict=True)

    @model_validator(mode="after")
    def validate_update(self) -> "AccountUpdate":
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError("Supply at least one account field and omit null values")
        return self


class AccountView(BaseModel):
    id: UUID
    username: str
    role: Literal["USER", "ADMIN"]
    is_active: bool
    created_at: datetime


class SessionView(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
