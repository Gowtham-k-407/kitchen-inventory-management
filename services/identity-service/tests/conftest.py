import os
from collections.abc import Generator
from pathlib import Path
from urllib.parse import urlparse

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_TEST_DB_URL = os.getenv(
    "IDENTITY_TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/kim_identity_test",
)
os.environ["IDENTITY_DATABASE_URL"] = DEFAULT_TEST_DB_URL
os.environ["ENVIRONMENT"] = "development"
os.environ["LOGIN_RATE_LIMIT_MAX_ATTEMPTS"] = "5"

from app.db import Base, get_db  # noqa: E402
from app.deps import get_login_rate_limiter  # noqa: E402
from app.main import app  # noqa: E402
from app.rbac_seed import seed_permissions_and_roles  # noqa: E402


def _ensure_test_database(sqlalchemy_url: str) -> None:
    parsed = urlparse(sqlalchemy_url.replace("+psycopg", ""))
    db_name = parsed.path.lstrip("/")
    admin_url = f"postgresql://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port or 5432}/postgres"
    with psycopg.connect(admin_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{db_name}"')


@pytest.fixture(scope="session")
def test_engine():
    _ensure_test_database(DEFAULT_TEST_DB_URL)
    service_root = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(service_root / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(service_root / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", DEFAULT_TEST_DB_URL)
    command.upgrade(alembic_cfg, "head")
    engine = create_engine(DEFAULT_TEST_DB_URL, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with TestingSession() as session:
        # Clean all tables in dependency-safe order before each test
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        if table_names:
            session.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))
            session.commit()
        seed_permissions_and_roles(session)
        get_login_rate_limiter()._buckets.clear()
        yield session


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
