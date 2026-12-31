import os
from collections.abc import Generator
from pathlib import Path
from urllib.parse import urlparse
import uuid

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from kim_contracts.authz import AuthorizeRequest, AuthorizeResponse, ScopeType
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_TEST_DB_URL = os.getenv(
    "INVENTORY_TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/kim_inventory_test",
)
os.environ["INVENTORY_DATABASE_URL"] = DEFAULT_TEST_DB_URL

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
import jwt  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402

from app.db import Base, get_db  # noqa: E402
from app.deps import get_authz_client, get_verifier  # noqa: E402
from app.main import app  # noqa: E402

if "_KIM_TEST_PRIV_PEM" not in os.environ:
    _PRIV_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    os.environ["_KIM_TEST_PRIV_PEM"] = _PRIV_KEY.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode("utf-8")
    os.environ["_KIM_TEST_PUB_PEM"] = _PRIV_KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("utf-8")
_PRIV_PEM = os.environ["_KIM_TEST_PRIV_PEM"]
_PUB_PEM = os.environ["_KIM_TEST_PUB_PEM"]


def mint_test_jwt(user_id: uuid.UUID, email: str = "user@kim.test") -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "email": email,
            "iss": "kim-identity",
            "aud": "kim-platform",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=15)).timestamp()),
            "jti": str(uuid.uuid4()),
            "token_type": "access",
            "ver": 1,
        },
        _PRIV_PEM,
        algorithm="RS256",
    )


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
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        if table_names:
            session.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))
            session.commit()
        yield session


class FakeAuthzPolicy:
    """Configurable tenant/location permission table simulating Identity /internal/authorize."""

    def __init__(self) -> None:
        self.grants: dict[tuple[uuid.UUID, uuid.UUID, uuid.UUID | None], tuple[ScopeType, set[str]]] = {}

    def grant(
        self, user_id: uuid.UUID, tenant_id: uuid.UUID, perms: set[str], *, scope: ScopeType = ScopeType.TENANT, location_id: uuid.UUID | None = None
    ) -> None:
        self.grants[(user_id, tenant_id, location_id)] = (scope, perms)

    async def authorize(self, req: AuthorizeRequest, *, fresh: bool = False) -> AuthorizeResponse:
        # Check exact location grant first, then tenant-wide grant
        entry = self.grants.get((req.user_id, req.tenant_id, req.location_id))  # type: ignore[arg-type]
        if entry is None and req.location_id is not None:
            entry = self.grants.get((req.user_id, req.tenant_id, None))  # type: ignore[arg-type]
        if entry is None:
            return AuthorizeResponse(allowed=False, reason="No membership", user_id=req.user_id)
        scope, perms = entry
        if scope == ScopeType.LOCATION and req.location_id is None and req.permission != "inventory.read":
            return AuthorizeResponse(allowed=False, reason="Location required", user_id=req.user_id)
        if req.permission in perms:
            return AuthorizeResponse(
                allowed=True,
                user_id=req.user_id,
                tenant_id=req.tenant_id,
                location_id=req.location_id,
                resolved_scope=scope,
                permissions=sorted(perms),
            )
        return AuthorizeResponse(allowed=False, reason=f"Missing {req.permission}", user_id=req.user_id)


@pytest.fixture()
def auth_policy() -> FakeAuthzPolicy:
    return FakeAuthzPolicy()


@pytest.fixture()
def client(db_session: Session, auth_policy: FakeAuthzPolicy) -> Generator[TestClient, None, None]:
    verifier = get_verifier()
    orig_pem = verifier.public_key_pem
    verifier.public_key_pem = _PUB_PEM

    authz_client = get_authz_client()
    orig_authz = authz_client.authorize
    authz_client.authorize = auth_policy.authorize  # type: ignore[method-assign]

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    verifier.public_key_pem = orig_pem
    authz_client.authorize = orig_authz  # type: ignore[method-assign]
