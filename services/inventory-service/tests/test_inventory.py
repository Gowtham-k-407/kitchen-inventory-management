from datetime import date, timedelta
from decimal import Decimal
import uuid

from fastapi.testclient import TestClient
from kim_contracts.authz import ScopeType

from tests.conftest import FakeAuthzPolicy, mint_test_jwt

OWNER_PERMS = {
    "inventory.read",
    "inventory.create",
    "inventory.update",
    "inventory.adjust",
    "inventory.consume",
    "inventory.transfer.request",
    "inventory.transfer.approve",
}
COOK_PERMS = {"inventory.read", "inventory.consume", "inventory.restock_request"}


def test_fefo_consumption_expired_exclusion_and_unit_conversion(
    client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    owner_id = uuid.uuid4()
    cook_id = uuid.uuid4()

    auth_policy.grant(owner_id, tenant_id, OWNER_PERMS, scope=ScopeType.TENANT)
    auth_policy.grant(cook_id, tenant_id, COOK_PERMS, scope=ScopeType.LOCATION, location_id=loc_id)

    owner_headers = {"Authorization": f"Bearer {mint_test_jwt(owner_id)}", "X-Tenant-ID": str(tenant_id), "X-Location-ID": str(loc_id)}
    cook_headers = {"Authorization": f"Bearer {mint_test_jwt(cook_id)}", "X-Tenant-ID": str(tenant_id), "X-Location-ID": str(loc_id)}

    ing = client.post(
        "/api/v1/ingredients",
        headers=owner_headers,
        json={"name": "Basmati Rice", "default_unit": "kilograms"},
    )
    assert ing.status_code == 201, ing.text
    ing_id = ing.json()["id"]
    assert ing.json()["default_unit"] == "kg"

    today = date.today()
    # Expired batch (must never be consumed)
    b_expired = client.post(
        "/api/v1/stock/batches",
        headers=owner_headers,
        json={"ingredient_id": ing_id, "quantity": 5, "unit": "kg", "expiry_date": (today - timedelta(days=2)).isoformat()},
    ).json()
    # Earlier expiring batch: 1000 g (= 1 kg)
    b_soon = client.post(
        "/api/v1/stock/batches",
        headers=owner_headers,
        json={"ingredient_id": ing_id, "quantity": 1000, "unit": "g", "expiry_date": (today + timedelta(days=2)).isoformat()},
    ).json()
    # Later expiring batch: 2 kg
    b_later = client.post(
        "/api/v1/stock/batches",
        headers=owner_headers,
        json={"ingredient_id": ing_id, "quantity": 2, "unit": "kg", "expiry_date": (today + timedelta(days=10)).isoformat()},
    ).json()

    # Incompatible unit rejected
    bad_unit = client.post(
        "/api/v1/stock/consume",
        headers=cook_headers,
        json={"ingredient_id": ing_id, "quantity": 1, "unit": "l", "reason": "Biryani prep"},
    )
    assert bad_unit.status_code == 422

    # Consume 1.5 kg -> must drain b_soon (1 kg) first, then 0.5 kg from b_later, skipping b_expired!
    consume = client.post(
        "/api/v1/stock/consume",
        headers=cook_headers,
        json={"ingredient_id": ing_id, "quantity": 1500, "unit": "g", "reason": "Lunch Biryani batch"},
    )
    assert consume.status_code == 200, consume.text
    movements = consume.json()
    assert len(movements) == 2
    assert movements[0]["batch_id"] == b_soon["id"]
    assert Decimal(movements[0]["quantity"]) == Decimal("1")
    assert movements[1]["batch_id"] == b_later["id"]
    assert Decimal(movements[1]["quantity"]) == Decimal("0.5")

    # Attempting to consume 3 kg (only 1.5 kg usable left even though 5 kg expired exists) must fail
    over_consume = client.post(
        "/api/v1/stock/consume",
        headers=cook_headers,
        json={"ingredient_id": ing_id, "quantity": 3, "unit": "kg", "reason": "Dinner prep"},
    )
    assert over_consume.status_code == 422

    # Cook cannot adjust stock (403)
    cook_adj = client.post(
        "/api/v1/stock/adjust",
        headers=cook_headers,
        json={"ingredient_id": ing_id, "adjustment_type": "WASTE_DISPOSAL", "quantity": 1, "unit": "kg", "reason": "Spoiled"},
    )
    assert cook_adj.status_code == 403

    # Owner disposes expired batch via WASTE_DISPOSAL
    dispose = client.post(
        "/api/v1/stock/adjust",
        headers=owner_headers,
        json={
            "ingredient_id": ing_id,
            "batch_id": b_expired["id"],
            "adjustment_type": "WASTE_DISPOSAL",
            "quantity": 5,
            "unit": "kg",
            "reason": "Expired rice disposed",
        },
    )
    assert dispose.status_code == 200

    # Set threshold & verify low stock alert
    client.put(
        "/api/v1/stock/thresholds",
        headers=owner_headers,
        json={"ingredient_id": ing_id, "min_quantity": 2, "max_quantity": 10, "unit": "kg"},
    )
    summary = client.get("/api/v1/inventory/summary?low_stock_only=true", headers=owner_headers).json()
    assert len(summary) == 1
    assert Decimal(summary[0]["usable_quantity"]) == Decimal("1.5")
    assert summary[0]["is_low_stock"] is True


def test_inter_location_transfer_and_tenant_isolation(
    client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    loc_1 = uuid.uuid4()
    loc_2 = uuid.uuid4()
    owner_a = uuid.uuid4()
    owner_b = uuid.uuid4()

    auth_policy.grant(owner_a, tenant_a, OWNER_PERMS, scope=ScopeType.TENANT)
    auth_policy.grant(owner_b, tenant_b, OWNER_PERMS, scope=ScopeType.TENANT)

    headers_a = {"Authorization": f"Bearer {mint_test_jwt(owner_a)}", "X-Tenant-ID": str(tenant_a)}
    headers_b = {"Authorization": f"Bearer {mint_test_jwt(owner_b)}", "X-Tenant-ID": str(tenant_b)}

    ing = client.post(
        "/api/v1/ingredients",
        headers=headers_a,
        json={"name": "Cooking Oil", "default_unit": "l"},
    ).json()
    exp_date = (date.today() + timedelta(days=5)).isoformat()

    client.post(
        "/api/v1/stock/batches",
        headers={**headers_a, "X-Location-ID": str(loc_1)},
        json={"ingredient_id": ing["id"], "quantity": 10, "unit": "l", "expiry_date": exp_date},
    )

    # Tenant B cannot see Tenant A's ingredients or stock
    assert client.get("/api/v1/ingredients", headers=headers_b).json() == []

    # Request transfer from loc_1 -> loc_2
    tr = client.post(
        "/api/v1/transfers",
        headers=headers_a,
        json={
            "source_location_id": str(loc_1),
            "destination_location_id": str(loc_2),
            "items": [{"ingredient_id": ing["id"], "quantity": 4, "unit": "l"}],
        },
    )
    assert tr.status_code == 201
    tr_id = tr.json()["id"]

    # Approve and dispatch -> deducted from loc_1, NOT YET in loc_2!
    client.post(f"/api/v1/transfers/{tr_id}/approve", headers=headers_a)
    client.post(f"/api/v1/transfers/{tr_id}/dispatch", headers=headers_a)

    loc1_sum = client.get("/api/v1/inventory/summary", headers={**headers_a, "X-Location-ID": str(loc_1)}).json()
    loc2_sum = client.get("/api/v1/inventory/summary", headers={**headers_a, "X-Location-ID": str(loc_2)}).json()
    assert Decimal(loc1_sum[0]["usable_quantity"]) == Decimal("6")
    assert Decimal(loc2_sum[0]["usable_quantity"]) == Decimal("0")

    # Confirm receipt -> appears in loc_2 preserving expiry date
    recv = client.post(f"/api/v1/transfers/{tr_id}/receive", headers=headers_a)
    assert recv.status_code == 200
    assert recv.json()["status"] == "RECEIVED"

    loc2_batches = client.get("/api/v1/stock/batches", headers={**headers_a, "X-Location-ID": str(loc_2)}).json()
    assert len(loc2_batches) == 1
    assert Decimal(loc2_batches[0]["remaining_quantity"]) == Decimal("4")
    assert loc2_batches[0]["expiry_date"] == exp_date
