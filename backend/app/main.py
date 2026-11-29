from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.api.admin import router as admin_router
from app.api.catalog import router as catalog_router
from app.api.auth import router as auth_router
from app.api.errors import invalid_request, persistence_unavailable
from app.api.generation import router as generation_router
from app.api.health import router as health_router
from app.api.projects import router as projects_router
from app.api.reports import router as reports_router
from app.auth.rate_limit import AuthRateLimiter
from app.core.config import Settings
from app.database.connection import build_engine
from app.services.generation import GenerationWorker


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        effective_settings = settings if settings is not None else Settings()
        engine = build_engine(effective_settings)
        application.state.settings = effective_settings
        application.state.db_engine = engine
        application.state.auth_rate_limiter = AuthRateLimiter(
            effective_settings.auth_attempts_per_minute,
        )
        worker = GenerationWorker(
            effective_settings.generation_workers, effective_settings.generation_attempts_per_minute,
        )
        application.state.generation_worker = worker
        try:
            yield
        finally:
            worker.close()
            engine.dispose()

    application = FastAPI(
        title="Architectural Design Engine",
        version="0.7.0",
        lifespan=lifespan,
    )
    application.add_exception_handler(RequestValidationError, invalid_request)
    application.add_exception_handler(SQLAlchemyError, persistence_unavailable)
    for router in (health_router, auth_router, projects_router, generation_router, reports_router, admin_router, catalog_router):
        application.include_router(router, prefix="/api/v1")
    return application


app = create_app()
