from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router
from app.core.config import Settings
from app.database.connection import build_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        engine = build_engine(settings if settings is not None else Settings())
        application.state.db_engine = engine
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="Architectural Design Engine",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.include_router(router, prefix="/api/v1")
    return application


app = create_app()
