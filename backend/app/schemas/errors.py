from pydantic import BaseModel


class ValidationIssue(BaseModel):
    location: list[str | int]
    code: str


class ValidationErrorResponse(BaseModel):
    detail: str
    errors: list[ValidationIssue]


class ErrorResponse(BaseModel):
    detail: str
