from fastapi.testclient import TestClient

from app.config import get_settings


def _service_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    resp = client.post(
        "/internal/service-tokens",
        json={
            "service_name": "inventory-service",
            "service_secret": settings.internal_service_secret,
            "target_audience": "kim-internal",
        },
    )
    assert resp.status_code == 200
    return {"X-Service-Authorization": f"Bearer {resp.json()['access_token']}"}


def _register_and_invite_staff(
    client: TestClient, owner_token: str, tenant_id: str, email: str, role_id: str, scope_type: str, location_ids: list[str]
) -> dict:
    inv = client.post(
        f"/api/v1/tenants/{tenant_id}/invitations",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "email": email,
            "role_id": role_id,
            "scope_type": scope_type,
            "location_ids": location_ids,
        },
    )
    assert inv.status_code == 201, inv.text
    reg = client.post(
        "/api/v1/auth/register-invited",
        json={
            "invitation_token": inv.json()["invitation_token"],
            "full_name": email.split("@")[0],
            "password": "StaffPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    return reg.json()


def test_rbac_location_scoping_cook_restrictions_and_live_revocation(client: TestClient) -> None:
    owner = client.post(
        "/api/v1/auth/register-business",
        json={
            "full_name": "Chain Owner",
            "email": "chain@kim-demo.com",
            "password": "OwnerPassword123!",
            "business_name": "Spice Chain",
            "business_type": "CHAIN",
            "initial_location_name": "Branch 1",
        },
    ).json()
    owner_token = owner["access_token"]
    tenant_id = owner["tenants"][0]["id"]
    branch_1_id = owner["tenants"][0]["locations"][0]["id"]

    branch_2 = client.post(
        f"/api/v1/tenants/{tenant_id}/locations",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"location_name": "Branch 2", "location_type": "RESTAURANT"},
    )
    assert branch_2.status_code == 201
    branch_2_id = branch_2.json()["id"]

    roles = client.get(
        f"/api/v1/tenants/{tenant_id}/roles",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    roles_by_name = {r["name"]: r for r in roles}

    # Invite Branch 1 Manager & Branch 1 Cook
    mgr = _register_and_invite_staff(
        client, owner_token, tenant_id, "mgr1@kim-demo.com", roles_by_name["MANAGER"]["id"], "LOCATION", [branch_1_id]
    )
    cook = _register_and_invite_staff(
        client, owner_token, tenant_id, "cook1@kim-demo.com", roles_by_name["COOK"]["id"], "LOCATION", [branch_1_id]
    )

    svc_headers = _service_headers(client)

    # Manager authorized for Branch 1 inventory & procurement approval
    auth_b1 = client.post(
        "/internal/authorize",
        headers=svc_headers,
        json={
            "user_id": mgr["user"]["id"],
            "permission": "procurement.approve",
            "tenant_id": tenant_id,
            "location_id": branch_1_id,
        },
    )
    assert auth_b1.status_code == 200
    assert auth_b1.json()["allowed"] is True

    # Manager CANNOT access unassigned Branch 2
    auth_b2 = client.post(
        "/internal/authorize",
        headers=svc_headers,
        json={
            "user_id": mgr["user"]["id"],
            "permission": "inventory.read",
            "tenant_id": tenant_id,
            "location_id": branch_2_id,
        },
    )
    assert auth_b2.json()["allowed"] is False

    # Cook CANNOT access management-only permissions
    cook_proc = client.post(
        "/internal/authorize",
        headers=svc_headers,
        json={
            "user_id": cook["user"]["id"],
            "permission": "procurement.approve",
            "tenant_id": tenant_id,
            "location_id": branch_1_id,
        },
    )
    assert cook_proc.json()["allowed"] is False

    cook_roles_endpoint = client.post(
        f"/api/v1/tenants/{tenant_id}/roles",
        headers={"Authorization": f"Bearer {cook['access_token']}"},
        json={"name": "HackerRole", "scope_type": "LOCATION", "permission_codes": ["inventory.read"]},
    )
    assert cook_roles_endpoint.status_code == 403

    # Custom role creation + immediate permission revocation
    custom = client.post(
        f"/api/v1/tenants/{tenant_id}/roles",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "name": "PrepLead",
            "description": "Custom prep role",
            "scope_type": "LOCATION",
            "permission_codes": ["inventory.read", "inventory.consume"],
        },
    )
    assert custom.status_code == 201
    custom_id = custom.json()["id"]

    assign = client.post(
        f"/api/v1/tenants/{tenant_id}/user-roles",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "user_id": cook["user"]["id"],
            "role_id": custom_id,
            "scope_type": "LOCATION",
            "location_id": branch_1_id,
        },
    )
    assert assign.status_code == 201

    # Update custom role to remove inventory.consume -> takes effect immediately
    upd = client.put(
        f"/api/v1/tenants/{tenant_id}/roles/{custom_id}/permissions",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"permission_codes": ["inventory.read"]},
    )
    assert upd.status_code == 200

    # Revoke original COOK assignment too -> cook loses inventory.consume immediately
    members = client.get(
        f"/api/v1/tenants/{tenant_id}/members",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    cook_member = next(m for m in members if m["user_id"] == cook["user"]["id"])
    cook_sys_assignment = next(r["assignment_id"] for r in cook_member["roles"] if r["role_name"] == "COOK")

    del_resp = client.delete(
        f"/api/v1/tenants/{tenant_id}/user-roles/{cook_sys_assignment}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert del_resp.status_code == 204

    after_revoke = client.post(
        "/internal/authorize",
        headers=svc_headers,
        json={
            "user_id": cook["user"]["id"],
            "permission": "inventory.consume",
            "tenant_id": tenant_id,
            "location_id": branch_1_id,
        },
    )
    assert after_revoke.json()["allowed"] is False


def test_privilege_escalation_prevention(client: TestClient) -> None:
    owner = client.post(
        "/api/v1/auth/register-business",
        json={
            "full_name": "Owner",
            "email": "esc-owner@kim-demo.com",
            "password": "OwnerPassword123!",
            "business_name": "Esc Cafe",
            "business_type": "SINGLE_RESTAURANT",
        },
    ).json()
    owner_token = owner["access_token"]
    tenant_id = owner["tenants"][0]["id"]
    roles = {
        r["name"]: r
        for r in client.get(
            f"/api/v1/tenants/{tenant_id}/roles", headers={"Authorization": f"Bearer {owner_token}"}
        ).json()
    }

    # Owner cannot create a PLATFORM-scoped custom role
    plat_custom = client.post(
        f"/api/v1/tenants/{tenant_id}/roles",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "name": "FakePlatform",
            "scope_type": "PLATFORM",
            "permission_codes": ["platform.tenants.read"],
        },
    )
    assert plat_custom.status_code == 403

    # Invite a BUSINESS_ADMIN (lacks tenant.update)
    b_admin = _register_and_invite_staff(
        client, owner_token, tenant_id, "badmin@kim-demo.com", roles["BUSINESS_ADMIN"]["id"], "TENANT", []
    )

    # BUSINESS_ADMIN cannot assign BUSINESS_OWNER to anyone (escalation blocked!)
    esc = client.post(
        f"/api/v1/tenants/{tenant_id}/user-roles",
        headers={"Authorization": f"Bearer {b_admin['access_token']}"},
        json={
            "user_id": b_admin["user"]["id"],
            "role_id": roles["BUSINESS_OWNER"]["id"],
            "scope_type": "TENANT",
        },
    )
    assert esc.status_code == 403

    # Audit log recorded role and invite actions
    logs = client.get(
        f"/api/v1/tenants/{tenant_id}/audit-logs",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert logs.status_code == 200
    assert len(logs.json()) >= 2
