from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.schemas.errors import ErrorResponse, ValidationErrorResponse


DATA_RESPONSES = {
    422: {"model": ValidationErrorResponse, "description": "Invalid input"},
    503: {"model": ErrorResponse, "description": "Persistence unavailable"},
}


async def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    details = [
        {
            "location": list(item["loc"][:1] if item["type"] == "extra_forbidden" else item["loc"]),
            "code": item["type"],
            **({"message": item["msg"]} if item["type"].startswith("requirements_") else {}),
        }
        for item in error.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": "بعض المدخلات غير صالحة.", "errors": details},
    )


async def persistence_unavailable(_: Request, _error: SQLAlchemyError) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "تعذّر الوصول إلى خدمة البيانات."},
    )
