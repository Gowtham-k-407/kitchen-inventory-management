from decimal import Decimal
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import VendorPriceHistory
from app.services.vendor_service import record_delivery_reliability
from tests.conftest import FakeAuthzPolicy, mint_test_jwt


def test_vendor_crud_price_history_comparison_and_isolation(
    db_session: Session, client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    user_a = uuid.uuid4()
    user_b = uuid.uuid4()

    auth_policy.grant(user_a, tenant_a, {"vendor.read", "vendor.create", "vendor.update"})
    auth_policy.grant(user_b, tenant_b, {"vendor.read"})

    headers_a = {"Authorization": f"Bearer {mint_test_jwt(user_a)}", "X-Tenant-ID": str(tenant_a)}
    headers_b = {"Authorization": f"Bearer {mint_test_jwt(user_b)}", "X-Tenant-ID": str(tenant_b)}

    v1 = client.post(
        "/api/v1/vendors",
        headers=headers_a,
        json={"name": "FreshFarm Wholesale", "contact_phone": "+91-9000000001"},
    ).json()
    v2 = client.post(
        "/api/v1/vendors",
        headers=headers_a,
        json={"name": "Metro Agro", "contact_phone": "+91-9000000002"},
    ).json()

    rice_id = uuid.uuid4()
    client.put(
        f"/api/v1/vendors/{v1['id']}/ingredients",
        headers=headers_a,
        json={
            "ingredient_id": str(rice_id),
            "ingredient_name": "Basmati Rice",
            "unit_price": 80,
            "unit": "kg",
            "min_order_quantity": 10,
            "lead_time_days": 1,
        },
    )
    # Update price -> records price history
    client.put(
        f"/api/v1/vendors/{v1['id']}/ingredients",
        headers=headers_a,
        json={
            "ingredient_id": str(rice_id),
            "ingredient_name": "Basmati Rice",
            "unit_price": 75,
            "unit": "kg",
            "min_order_quantity": 10,
            "lead_time_days": 1,
        },
    )
    client.put(
        f"/api/v1/vendors/{v2['id']}/ingredients",
        headers=headers_a,
        json={
            "ingredient_id": str(rice_id),
            "ingredient_name": "Basmati Rice",
            "unit_price": 95,
            "unit": "kg",
            "min_order_quantity": 25,
            "lead_time_days": 4,
        },
    )

    history = db_session.scalars(
        select(VendorPriceHistory).where(VendorPriceHistory.vendor_id == uuid.UUID(v1["id"]))
    ).all()
    assert len(history) == 2

    record_delivery_reliability(db_session, tenant_id=tenant_a, vendor_id=uuid.UUID(v1["id"]), on_time=True)

    cmp = client.get(
        f"/api/v1/vendors/compare?ingredient_id={rice_id}&required_quantity=15",
        headers=headers_a,
    )
    assert cmp.status_code == 200
    ranked = cmp.json()
    assert len(ranked) == 2
    assert ranked[0]["vendor_name"] == "FreshFarm Wholesale"
    assert Decimal(ranked[0]["reliability_score"]) == Decimal("100.00")

    # Tenant B cannot view Tenant A vendors
    assert client.get("/api/v1/vendors", headers=headers_b).json() == []
