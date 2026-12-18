import uuid
from fastapi.testclient import TestClient

from tests.conftest import FakeAuthzPolicy, mint_test_jwt


def test_csv_deduplication_manual_webhook_and_no_fake_rest(
    client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_id = uuid.uuid4()
    other_tenant = uuid.uuid4()
    loc_id = uuid.uuid4()
    user_id = uuid.uuid4()
    other_user = uuid.uuid4()

    auth_policy.grant(user_id, tenant_id, {"billing.read", "billing.import", "billing.manage"})
    auth_policy.grant(other_user, other_tenant, {"billing.read"})

    headers = {
        "Authorization": f"Bearer {mint_test_jwt(user_id)}",
        "X-Tenant-ID": str(tenant_id),
        "X-Location-ID": str(loc_id),
    }
    other_headers = {
        "Authorization": f"Bearer {mint_test_jwt(other_user)}",
        "X-Tenant-ID": str(other_tenant),
        "X-Location-ID": str(loc_id),
    }

    csv_payload = (
        "sale_date,dish_name,quantity_sold,unit_price,external_reference\n"
        "2026-12-01,Chicken Biryani,25,280,POS-1001\n"
        "2026-12-01,Fried Rice,-3,180,POS-1002\n"
        "2026-12-02,Chicken 65,12,220,POS-1003\n"
    )
    r1 = client.post("/api/v1/sales/import-csv", headers=headers, content=csv_payload)
    assert r1.status_code == 201, r1.text
    job1 = r1.json()
    assert job1["status"] == "PARTIAL"
    assert job1["imported_records"] == 2
    assert job1["failed_records"] == 1
    assert job1["duplicate_records"] == 0

    # Re-importing same CSV detects duplicates cleanly
    r2 = client.post("/api/v1/sales/import-csv", headers=headers, content=csv_payload)
    assert r2.status_code == 201
    assert r2.json()["imported_records"] == 0
    assert r2.json()["duplicate_records"] == 2

    # Manual entry fallback
    manual = client.post(
        "/api/v1/sales/manual",
        headers=headers,
        json={"items": [{"sale_date": "2026-12-03", "dish_name": "Chicken Biryani", "quantity_sold": 10, "unit_price": 280}]},
    )
    assert manual.status_code == 201
    assert manual.json()["imported_records"] == 1

    # Webhook integration with secret check
    pos = client.post(
        "/api/v1/pos/integrations",
        headers=headers,
        json={"provider_name": "LocalPOS", "integration_type": "WEBHOOK", "webhook_secret": "supersecret123"},
    )
    assert pos.status_code == 201
    pos_id = pos.json()["id"]

    bad_wh = client.post(
        "/api/v1/pos/webhook",
        headers={**headers, "X-Webhook-Secret": "wrongsecret"},
        json={
            "provider_name": "LocalPOS",
            "events": [{"sale_date": "2026-12-03", "dish_name": "Fried Rice", "quantity_sold": 5}],
        },
    )
    assert bad_wh.status_code == 401

    good_wh = client.post(
        "/api/v1/pos/webhook",
        headers={**headers, "X-Webhook-Secret": "supersecret123"},
        json={
            "provider_name": "LocalPOS",
            "events": [{"sale_date": "2026-12-03", "dish_name": "Fried Rice", "quantity_sold": 5, "external_reference": "WH-1"}],
        },
    )
    assert good_wh.status_code == 201
    assert good_wh.json()["imported_records"] == 1

    # External unconfigured REST adapter returns clear error instead of fake data
    sync_resp = client.post(f"/api/v1/pos/integrations/{pos_id}/sync", headers=headers)
    assert sync_resp.status_code == 422

    # Tenant isolation
    assert client.get("/api/v1/sales", headers=other_headers).json() == []
    assert len(client.get("/api/v1/sales", headers=headers).json()) == 4
