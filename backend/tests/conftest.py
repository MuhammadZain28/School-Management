import os
from collections.abc import Iterator

import psycopg
import psycopg.sql
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.db import configure_database, get_engine, get_session_factory
from app.core.deps import ActionContext, Actor

TEST_ADMIN_PASSWORD = "test-admin-password"
DEFAULT_TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://postgres:adb172@localhost:5432/schooldb_test",
)


def _ensure_test_database(url: str) -> None:
    """Create the test database if it does not exist on the local PostgreSQL server."""
    db_name = url.rsplit("/", 1)[-1]
    admin_url = url.rsplit("/", 1)[0] + "/postgres"
    with psycopg.connect(admin_url, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,)).fetchone()
        if not exists:
            conn.execute(
                psycopg.sql.SQL("CREATE DATABASE {}").format(psycopg.sql.Identifier(db_name))
            )


@pytest.fixture(scope="session", autouse=True)
def setup_test_database() -> Iterator[str]:
    _ensure_test_database(DEFAULT_TEST_DB_URL)
    os.environ["DATABASE_URL"] = DEFAULT_TEST_DB_URL
    settings.DATABASE_URL = DEFAULT_TEST_DB_URL
    settings.API_SECRET = ""
    configure_database(DEFAULT_TEST_DB_URL)

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option(
        "sqlalchemy.url",
        DEFAULT_TEST_DB_URL.replace("postgresql://", "postgresql+psycopg://", 1),
    )
    command.upgrade(alembic_cfg, "head")
    yield DEFAULT_TEST_DB_URL
    get_engine().dispose()


@pytest.fixture(autouse=True)
def clean_database(setup_test_database: str) -> Iterator[None]:
    """Reset transactional and test tables between tests while preserving reference seed."""
    clock.set_clock_override(None)
    engine = get_engine()
    with engine.begin() as conn:
        # Disable immutability/delete triggers temporarily ONLY inside test cleanup
        conn.execute(text("SET session_replication_role = 'replica';"))
        for tbl in (
            "admin_sessions",
            "admin_credentials",
            "voice_turns",
            "voice_commands",
            "voice_sessions",
            "audit_log",
            "payments",
            "invoice_item_excluded_books",
            "fee_invoice_items",
            "fee_invoices",
            "student_attendance",
            "teacher_attendance",
            "book_package_items",
            "book_packages",
            "books",
            "student_enrollments",
            "students",
            "teachers",
            "academic_years",
        ):
            conn.execute(text(f"TRUNCATE TABLE {tbl} RESTART IDENTITY CASCADE;"))
        conn.execute(
            text(
                """
                DELETE FROM classes
                WHERE class_name NOT IN (
                    'PlayGroup', 'Nursery', 'Prep',
                    'Class 1', 'Class 2', 'Class 3', 'Class 4', 'Class 5',
                    'Class 6', 'Class 7', 'Class 8', 'Class 9', 'Class 10'
                );
                """
            )
        )
        conn.execute(text("SET session_replication_role = 'origin';"))
        conn.execute(text("UPDATE number_sequences SET next_value = 1, last_year = NULL;"))
        conn.execute(
            text(
                """
                UPDATE app_settings
                SET value = '{"enabled": false, "language": "en", "command_catalog": "requirements-v1", "store_audio": false, "store_transcripts": false}'::jsonb
                WHERE key = 'voice';
                """
            )
        )
    yield
    clock.set_clock_override(None)


@pytest.fixture()
def db_session() -> Iterator[Session]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@pytest.fixture()
def client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as tc:
        status_response = tc.get("/api/v1/auth/status")
        assert status_response.status_code == 200
        if status_response.json()["setup_required"]:
            auth_response = tc.post(
                "/api/v1/auth/setup",
                json={"password": TEST_ADMIN_PASSWORD},
            )
        else:
            auth_response = tc.post(
                "/api/v1/auth/login",
                json={"username": "admin", "password": TEST_ADMIN_PASSWORD},
            )
        assert auth_response.status_code in (200, 201)
        tc.headers.update({"Authorization": f"Bearer {auth_response.json()['access_token']}"})
        yield tc
        tc.post("/api/v1/auth/logout")


@pytest.fixture()
def ui_ctx() -> ActionContext:
    return ActionContext(actor=Actor(), source="ui", voice_command_id=None)
