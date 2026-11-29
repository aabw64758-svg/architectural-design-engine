from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg.sql import SQL, Identifier
from sqlalchemy.orm import Session

from app.auth.bootstrap_admin import create_admin
from app.core.config import Settings
from app.database.connection import build_engine
from app.main import create_app
from app.schemas.accounts import AccountCreate


@pytest.fixture(scope="session")
def migrated_settings() -> Iterator[Settings]:
    settings = Settings()
    database_name = f"ade_test_{uuid4().hex}"
    admin_engine = build_engine(settings)
    try:
        with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            driver_connection = connection.connection.driver_connection
            driver_connection.execute(SQL("CREATE DATABASE {}").format(Identifier(database_name)))

        test_settings = settings.model_copy(update={"postgres_db": database_name})
        test_engine = build_engine(test_settings)
        try:
            config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
            with test_engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                command.upgrade(config, "head")
                command.check(config)
            with Session(test_engine) as db:
                create_admin(db, AccountCreate(username="test.admin", password="test-admin-password"))
            yield test_settings
        finally:
            test_engine.dispose()
            with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
                driver_connection = connection.connection.driver_connection
                driver_connection.execute(SQL("DROP DATABASE {}").format(Identifier(database_name)))
    finally:
        admin_engine.dispose()


@pytest.fixture
def api(migrated_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(migrated_settings)) as client:
        yield client
