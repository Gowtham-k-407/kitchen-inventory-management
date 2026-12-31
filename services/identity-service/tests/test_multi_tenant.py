from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.auth_service import bootstrap_platform_admin


def test_cross_tenant_isolation_and_platform_admin_boundaries(client: TestClient, db_session: Session) -> None:
    tenant_a = client.post(
        "/api/v1/auth/register-business",
        json={
            "full_name": "Owner A",
            "email": "ownera@kim-demo.com",
            "password": "Password123!",
            "business_name": "Tenant A Kitchen",
            "business_type": "SINGLE_RESTAURANT",
        },
    ).json()
    tenant_b = client.post(
        "/api/v1/auth/register-business",
        json={
            "full_name": "Owner B",
            "email": "ownerb@kim-demo.com",
            "password": "Password123!",
            "business_name": "Tenant B Kitchen",
            "business_type": "SINGLE_RESTAURANT",
        },
    ).json()

    token_a = tenant_a["access_token"]
    id_a = tenant_a["tenants"][0]["id"]
    id_b = tenant_b["tenants"][0]["id"]

    # Tenant A cannot read Tenant B details, locations, members, roles, or audit logs
    assert client.get(f"/api/v1/tenants/{id_b}", headers={"Authorization": f"Bearer {token_a}"}).status_code == 403
    assert client.get(f"/api/v1/tenants/{id_b}/locations", headers={"Authorization": f"Bearer {token_a}"}).status_code == 403
    assert client.get(f"/api/v1/tenants/{id_b}/members", headers={"Authorization": f"Bearer {token_a}"}).status_code == 403
    assert client.get(f"/api/v1/tenants/{id_b}/roles", headers={"Authorization": f"Bearer {token_a}"}).status_code == 403
    assert client.get(f"/api/v1/tenants/{id_b}/audit-logs", headers={"Authorization": f"Bearer {token_a}"}).status_code == 403

    # Tenant A cannot create location in Tenant B or spoof X-Tenant-ID mismatch
    assert (
        client.post(
            f"/api/v1/tenants/{id_b}/locations",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"location_name": "Spoofed", "location_type": "RESTAURANT"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/tenants/{id_a}/locations",
            headers={"Authorization": f"Bearer {token_a}", "X-Tenant-ID": id_b},
        ).status_code
        == 403
    )

    # Tenant Owner A cannot access platform admin endpoints
    assert client.get("/api/v1/platform/tenants", headers={"Authorization": f"Bearer {token_a}"}).status_code == 403

    # Bootstrapped PLATFORM_ADMIN can view platform tenants, but cannot modify Tenant A operational data without membership
    bootstrap_platform_admin(
        db_session, email="platform@kim-demo.com", full_name="Platform Admin", password="AdminPassword123!"
    )
    p_login = client.post(
        "/api/v1/auth/login",
        json={"email": "platform@kim-demo.com", "password": "AdminPassword123!"},
    ).json()
    p_token = p_login["access_token"]

    plat_tenants = client.get("/api/v1/platform/tenants", headers={"Authorization": f"Bearer {p_token}"})
    assert plat_tenants.status_code == 200
    assert len(plat_tenants.json()) == 2

    # Platform admin cannot impersonate Tenant A operations without membership
    assert client.get(f"/api/v1/tenants/{id_a}/members", headers={"Authorization": f"Bearer {p_token}"}).status_code == 403

    # Unauthenticated internal service endpoints rejected
    assert client.post("/internal/authorize", json={"user_id": tenant_a["user"]["id"], "permission": "tenant.read"}).status_code == 401
