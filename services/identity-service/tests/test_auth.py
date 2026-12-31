from datetime import datetime, timedelta, timezone
import uuid

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import get_key_manager
from app.models import User
from app.services.auth_service import bootstrap_platform_admin


def register_owner(client: TestClient, email: str, business_name: str, business_type: str = "SINGLE_RESTAURANT") -> dict:
    resp = client.post(
        "/api/v1/auth/register-business",
        json={
            "full_name": "Owner User",
            "email": email,
            "password": "StrongPassword123!",
            "business_name": business_name,
            "business_type": business_type,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_register_business_pushcart_and_login_flow(client: TestClient, db_session: Session) -> None:
    data = register_owner(client, "cart@kim-demo.com", "Street Spice Cart", "PUSHCART")
    assert data["user"]["is_platform_admin"] is False
    assert len(data["tenants"]) == 1
    assert data["tenants"][0]["business_type"] == "PUSHCART"
    assert data["tenants"][0]["locations"][0]["location_type"] == "MOBILE_CART"

    # Password hash stored using Argon2id
    user = db_session.scalar(select(User).where(User.email == "cart@kim-demo.com"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")

    # Login success
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "cart@kim-demo.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()

    # Invalid credentials -> 401
    bad_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "cart@kim-demo.com", "password": "WrongPassword!"},
    )
    assert bad_resp.status_code == 401


def test_login_rate_limiting_and_inactive_user(client: TestClient, db_session: Session) -> None:
    register_owner(client, "rate@kim-demo.com", "Rate Cafe")
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"email": "rate@kim-demo.com", "password": "wrong"})
        assert r.status_code == 401

    blocked = client.post("/api/v1/auth/login", json={"email": "rate@kim-demo.com", "password": "StrongPassword123!"})
    assert blocked.status_code == 429

    # Deactivate user & clear rate limit bucket to test inactive rejection
    user = db_session.scalar(select(User).where(User.email == "rate@kim-demo.com"))
    assert user is not None
    user.is_active = False
    db_session.commit()
    from app.deps import get_login_rate_limiter

    get_login_rate_limiter()._buckets.clear()
    inactive_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "rate@kim-demo.com", "password": "StrongPassword123!"},
    )
    assert inactive_resp.status_code == 401


def test_refresh_rotation_reuse_detection_and_logout(client: TestClient) -> None:
    data = register_owner(client, "rotate@kim-demo.com", "Rotate Kitchen")
    refresh_1 = data["refresh_token"]

    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert r2.status_code == 200
    refresh_2 = r2.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Reusing already rotated refresh_1 revokes the entire family (including refresh_2)
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse.status_code == 401

    revoked_family = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert revoked_family.status_code == 401

    # Logout revokes new session refresh token
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@kim-demo.com", "password": "StrongPassword123!"},
    ).json()
    logout_resp = client.post("/api/v1/auth/logout", json={"refresh_token": login_resp["refresh_token"]})
    assert logout_resp.status_code == 204
    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": login_resp["refresh_token"]})
    assert after_logout.status_code == 401


def test_jwt_jwks_expired_and_invalid_signature(client: TestClient) -> None:
    jwks = client.get("/api/v1/auth/.well-known/jwks.json")
    assert jwks.status_code == 200
    assert len(jwks.json()["keys"]) == 1

    km = get_key_manager()
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "email": "x@kim-demo.com",
            "iss": "kim-identity",
            "aud": "kim-platform",
            "iat": int((now - timedelta(minutes=20)).timestamp()),
            "exp": int((now - timedelta(minutes=5)).timestamp()),
            "jti": str(uuid.uuid4()),
            "token_type": "access",
        },
        km._private_pem,
        algorithm="RS256",
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401


def test_password_reset_and_platform_admin_bootstrap(client: TestClient, db_session: Session) -> None:
    data = register_owner(client, "reset@kim-demo.com", "Reset Bistro")
    reset_req = client.post("/api/v1/auth/password-reset/request", json={"email": "reset@kim-demo.com"})
    assert reset_req.status_code == 200
    reset_token = reset_req.json()["dev_reset_token"]

    confirm = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"reset_token": reset_token, "new_password": "NewStrongPassword999!"},
    )
    assert confirm.status_code == 204

    # Old refresh token revoked on password reset
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]}).status_code == 401

    # New password works
    ok_login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@kim-demo.com", "password": "NewStrongPassword999!"},
    )
    assert ok_login.status_code == 200

    # Protected platform admin bootstrap
    admin = bootstrap_platform_admin(
        db_session, email="sysadmin@kim-demo.com", full_name="Root Admin", password="AdminPassword123!"
    )
    assert admin.is_platform_admin is True
