from datetime import date, timedelta
from decimal import Decimal
import uuid

from fastapi.testclient import TestClient

from app.deps import get_http_client
from tests.conftest import FakeAuthzPolicy, mint_test_jwt


class _FakeResponse:
    def __init__(self, status_code: int, body: dict) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> dict:
        return self._body


def test_po_lifecycle_manual_export_and_goods_receipt(
    client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_id = uuid.uuid4()
    other_tenant = uuid.uuid4()
    loc_id = uuid.uuid4()
    cook_id = uuid.uuid4()
    mgr_id = uuid.uuid4()
    other_user = uuid.uuid4()

    auth_policy.grant(cook_id, tenant_id, {"inventory.restock_request", "procurement.read"})
    auth_policy.grant(
        mgr_id,
        tenant_id,
        {"inventory.restock_request", "procurement.read", "procurement.create", "procurement.approve", "procurement.receive"},
    )
    auth_policy.grant(other_user, other_tenant, {"procurement.read"})

    cook_h = {"Authorization": f"Bearer {mint_test_jwt(cook_id)}", "X-Tenant-ID": str(tenant_id), "X-Location-ID": str(loc_id)}
    mgr_h = {"Authorization": f"Bearer {mint_test_jwt(mgr_id)}", "X-Tenant-ID": str(tenant_id), "X-Location-ID": str(loc_id)}
    other_h = {"Authorization": f"Bearer {mint_test_jwt(other_user)}", "X-Tenant-ID": str(other_tenant)}

    rice_id = uuid.uuid4()
    vendor_id = uuid.uuid4()

    # Cook creates requisition
    req_resp = client.post(
        "/api/v1/requisitions",
        headers=cook_h,
        json={"ingredient_id": str(rice_id), "ingredient_name": "Basmati Rice", "requested_quantity": 25, "unit": "kg"},
    )
    assert req_resp.status_code == 201
    req_id = req_resp.json()["id"]

    # Manager creates PO from requisition
    po_resp = client.post(
        "/api/v1/purchase-orders",
        headers=mgr_h,
        json={
            "vendor_id": str(vendor_id),
            "vendor_name": "FreshFarm Wholesale",
            "requisition_ids": [req_id],
            "items": [
                {
                    "ingredient_id": str(rice_id),
                    "ingredient_name": "Basmati Rice",
                    "ordered_quantity": 25,
                    "unit": "kg",
                    "unit_price": 75,
                }
            ],
        },
    )
    assert po_resp.status_code == 201
    po_id = po_resp.json()["id"]
    assert Decimal(po_resp.json()["total_amount"]) == Decimal("1875.00")

    # Submit -> Approve -> Dispatch (manual export, never fake vendor API)
    assert client.post(f"/api/v1/purchase-orders/{po_id}/submit", headers=mgr_h).json()["status"] == "PENDING_APPROVAL"
    # Cook cannot approve PO
    assert client.post(f"/api/v1/purchase-orders/{po_id}/approve", headers=cook_h).status_code == 403
    assert client.post(f"/api/v1/purchase-orders/{po_id}/approve", headers=mgr_h).json()["status"] == "APPROVED"

    disp = client.post(f"/api/v1/purchase-orders/{po_id}/dispatch", headers=mgr_h).json()
    assert disp["status"] == "SUBMITTED"
    assert disp["submission_mode"] == "MANUAL_EXPORT"

    exp = client.get(f"/api/v1/purchase-orders/{po_id}/export", headers=mgr_h).json()
    assert exp["submission_mode"] == "MANUAL_EXPORT"

    # Mock downstream Inventory & Vendor HTTP calls on goods receipt
    http_client = get_http_client()
    orig_req = http_client.request
    captured_calls: list[tuple[str, str, str | None]] = []

    async def _fake_request(method: str, url: str, **kwargs):  # type: ignore[no-untyped-def]
        captured_calls.append((method, url, kwargs.get("idempotency_key")))
        if "/internal/batches/receive" in url:
            return _FakeResponse(200, {"idempotent_replay": False, "batches_created": 1, "batch_ids": [str(uuid.uuid4())]})
        return _FakeResponse(200, {"ok": True})

    http_client.request = _fake_request  # type: ignore[method-assign]
    try:
        recv = client.post(
            f"/api/v1/purchase-orders/{po_id}/receive",
            headers=mgr_h,
            json={
                "delivered_on_time": True,
                "items": [
                    {
                        "ingredient_id": str(rice_id),
                        "received_quantity": 25,
                        "expiry_date": (date.today() + timedelta(days=90)).isoformat(),
                    }
                ],
            },
        )
        assert recv.status_code == 200, recv.text
        assert recv.json()["status"] == "RECEIVED"
        assert recv.json()["deliveries"][0]["inventory_sync_status"] == "SYNCED"
        assert any("/internal/batches/receive" in c[1] and c[2] is not None for c in captured_calls)
    finally:
        http_client.request = orig_req  # type: ignore[method-assign]

    # Tenant isolation
    assert client.get("/api/v1/purchase-orders", headers=other_h).json() == []
