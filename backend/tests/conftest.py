from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg.sql import SQL, Identifier
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.bootstrap_admin import create_admin
from app.auth.credentials import password_hasher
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
                command.upgrade(config, "0001_accounts_and_projects")
                legacy_id = uuid4()
                connection.execute(
                    text("""
                        INSERT INTO users (id, username, password_hash, role_id)
                        SELECT :id, 'legacy.owner', :password_hash, id FROM roles WHERE name = 'USER'
                    """),
                    {"id": legacy_id, "password_hash": password_hasher.hash("legacy-password")},
                )
                connection.execute(
                    text("INSERT INTO projects (id, user_id, name) VALUES (:id, :owner, 'Legacy draft')"),
                    {"id": uuid4(), "owner": legacy_id},
                )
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
