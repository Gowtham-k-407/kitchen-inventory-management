"""End-to-End multi-service verification running all 8 microservices + API Gateway against PostgreSQL."""
from datetime import date, timedelta
from decimal import Decimal
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parent.parent

SERVICES: list[tuple[str, Path, int]] = [
    ("identity-service", ROOT / "services" / "identity-service", 8001),
    ("inventory-service", ROOT / "services" / "inventory-service", 8002),
    ("recipe-service", ROOT / "services" / "recipe-service", 8003),
    ("billing-integration-service", ROOT / "services" / "billing-integration-service", 8004),
    ("forecasting-service", ROOT / "services" / "forecasting-service", 8005),
    ("expiry-promotion-service", ROOT / "services" / "expiry-promotion-service", 8006),
    ("vendor-service", ROOT / "services" / "vendor-service", 8007),
    ("procurement-service", ROOT / "services" / "procurement-service", 8008),
    ("api-gateway", ROOT / "gateway", 8000),
]


def _wait_for_health(client: httpx.Client, url: str, name: str, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = client.get(url)
            if r.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.4)
    raise RuntimeError(f"Service {name} failed health check at {url}")


def run_e2e_suite(gw_url: str = "http://127.0.0.1:8000") -> None:
    with httpx.Client(base_url=gw_url, timeout=20.0) as c:
        # 1. Register multi-branch Chain Business Owner
        suffix = str(int(time.time()))
        owner_email = f"e2e-owner-{suffix}@kim-demo.com"
        reg = c.post(
            "/api/v1/auth/register-business",
            json={
                "full_name": "E2E Chain Owner",
                "email": owner_email,
                "password": "OwnerPassword123!",
                "business_name": f"E2E Spice Chain {suffix}",
                "business_type": "CHAIN",
                "initial_location_name": "Branch 1",
            },
        )
        assert reg.status_code == 201, reg.text
        owner_data = reg.json()
        owner_tok = owner_data["access_token"]
        tenant_id = owner_data["tenants"][0]["id"]
        branch_1_id = owner_data["tenants"][0]["locations"][0]["id"]
        owner_h = {"Authorization": f"Bearer {owner_tok}", "X-Tenant-ID": tenant_id, "X-Location-ID": branch_1_id}

        # 2. Add Branch 2
        b2 = c.post(
            f"/api/v1/tenants/{tenant_id}/locations",
            headers=owner_h,
            json={"location_name": "Branch 2", "location_type": "RESTAURANT"},
        )
        assert b2.status_code == 201, b2.text
        branch_2_id = b2.json()["id"]

        # 3. Invite Manager & Cook scoped to Branch 1
        roles = {r["name"]: r for r in c.get(f"/api/v1/tenants/{tenant_id}/roles", headers=owner_h).json()}
        mgr_inv = c.post(
            f"/api/v1/tenants/{tenant_id}/invitations",
            headers=owner_h,
            json={"email": f"e2e-mgr-{suffix}@kim-demo.com", "role_id": roles["MANAGER"]["id"], "scope_type": "LOCATION", "location_ids": [branch_1_id]},
        ).json()
        mgr = c.post(
            "/api/v1/auth/register-invited",
            json={"invitation_token": mgr_inv["invitation_token"], "full_name": "Branch 1 Manager", "password": "ManagerPassword123!"},
        ).json()
        mgr_h = {"Authorization": f"Bearer {mgr['access_token']}", "X-Tenant-ID": tenant_id, "X-Location-ID": branch_1_id}

        cook_inv = c.post(
            f"/api/v1/tenants/{tenant_id}/invitations",
            headers=owner_h,
            json={"email": f"e2e-cook-{suffix}@kim-demo.com", "role_id": roles["COOK"]["id"], "scope_type": "LOCATION", "location_ids": [branch_1_id]},
        ).json()
        cook = c.post(
            "/api/v1/auth/register-invited",
            json={"invitation_token": cook_inv["invitation_token"], "full_name": "Branch 1 Cook", "password": "CookPassword123!"},
        ).json()
        cook_h = {"Authorization": f"Bearer {cook['access_token']}", "X-Tenant-ID": tenant_id, "X-Location-ID": branch_1_id}

        # Verify RBAC cross-service enforcement: Cook cannot create ingredients, Manager cannot access Branch 2
        assert c.post("/api/v1/ingredients", headers=cook_h, json={"name": "Salt", "default_unit": "kg"}).status_code == 403
        assert (
            c.get("/api/v1/inventory/summary", headers={"Authorization": f"Bearer {mgr['access_token']}", "X-Tenant-ID": tenant_id, "X-Location-ID": branch_2_id}).status_code
            == 403
        )

        # 4. Create Ingredients & Seed Starter Dishes (cross-service Recipe -> Inventory lookup)
        rice = c.post("/api/v1/ingredients", headers=mgr_h, json={"name": "Basmati Rice", "default_unit": "kg"}).json()
        chicken = c.post("/api/v1/ingredients", headers=mgr_h, json={"name": "Chicken", "default_unit": "kg"}).json()
        onion = c.post("/api/v1/ingredients", headers=mgr_h, json={"name": "Onion", "default_unit": "kg"}).json()
        oil = c.post("/api/v1/ingredients", headers=mgr_h, json={"name": "Cooking Oil", "default_unit": "l"}).json()
        masala = c.post("/api/v1/ingredients", headers=mgr_h, json={"name": "Chicken 65 Masala", "default_unit": "kg"}).json()

        seeded = c.post("/api/v1/dishes/seed-starter-catalogue", headers=mgr_h, json={})
        assert seeded.status_code == 200, seeded.text
        assert len(seeded.json()) == 6

        # Receive low stock of Rice (2 kg) and expiring batch of Chicken 65 Masala (0.6 kg expiring in 2 days)
        today = date.today()
        c.post("/api/v1/stock/batches", headers=mgr_h, json={"ingredient_id": rice["id"], "quantity": 2, "unit": "kg", "unit_cost": 80, "expiry_date": (today + timedelta(days=90)).isoformat()})
        c.post("/api/v1/stock/batches", headers=mgr_h, json={"ingredient_id": masala["id"], "quantity": 0.6, "unit": "kg", "unit_cost": 400, "expiry_date": (today + timedelta(days=2)).isoformat()})

        # 5. Import 24 days of CSV Sales -> Trigger Forecasting -> Verify ML & Shortage
        csv_lines = ["sale_date,dish_name,quantity_sold,unit_price,external_reference"]
        for d_off in range(24, 0, -1):
            sd = (today - timedelta(days=d_off)).isoformat()
            csv_lines.append(f"{sd},Chicken Biryani,{25 + (d_off % 5)},280,E2E-{suffix}-{d_off}")
        imp = c.post("/api/v1/sales/import-csv", headers=mgr_h, content="\n".join(csv_lines))
        assert imp.status_code == 201, imp.text
        assert imp.json()["imported_records"] == 24

        fc = c.post("/api/v1/forecasts/run", headers=mgr_h, json={"horizon_days": 7, "holiday_dates": []})
        assert fc.status_code == 201, fc.text
        fc_data = fc.json()
        assert fc_data["data_sufficiency"] == "DATA_SUFFICIENT"
        rice_rep = next(r for r in fc_data["replenishments"] if r["ingredient_id"] == rice["id"])
        assert Decimal(rice_rep["shortage_quantity"]) > 0

        # 6. Expiry Scan & Manager Approval (Expiry -> Inventory + Recipe + Billing)
        scan = c.post("/api/v1/expiry/scan", headers=mgr_h, json={"warning_days": 5})
        assert scan.status_code == 201, scan.text
        promos = scan.json()["recommendations"]
        assert len(promos) >= 1
        masala_promo = next(p for p in promos if p["ingredient_id"] == masala["id"])
        assert "Buy 2 Chicken Biryani, Get 1 Chicken 65 Free" in masala_promo["offer_description"]

        # Cook cannot approve promotion; Manager approves & activates
        assert c.post(f"/api/v1/promotions/recommendations/{masala_promo['id']}/approve", headers=cook_h).status_code == 403
        assert c.post(f"/api/v1/promotions/recommendations/{masala_promo['id']}/approve", headers=mgr_h).json()["status"] == "APPROVED"

        # 7. Vendor -> Procurement -> Goods Receipt -> Inventory Stock Increased!
        vendor = c.post("/api/v1/vendors", headers=mgr_h, json={"name": f"E2E Fresh Wholesale {suffix}"}).json()
        c.put(
            f"/api/v1/vendors/{vendor['id']}/ingredients",
            headers=mgr_h,
            json={"ingredient_id": rice["id"], "ingredient_name": "Basmati Rice", "unit_price": 75, "unit": "kg", "min_order_quantity": 10, "lead_time_days": 1},
        )
        reqs = c.post("/api/v1/requisitions/from-forecast", headers=mgr_h)
        assert reqs.status_code == 201, reqs.text
        rice_req = next(r for r in reqs.json() if r["ingredient_id"] == rice["id"])

        cmp_opts = c.get(f"/api/v1/procurement/vendor-options?ingredient_id={rice['id']}", headers=mgr_h).json()
        assert len(cmp_opts) == 1

        po = c.post(
            "/api/v1/purchase-orders",
            headers=mgr_h,
            json={
                "vendor_id": vendor["id"],
                "vendor_name": vendor["name"],
                "requisition_ids": [rice_req["id"]],
                "items": [{"ingredient_id": rice["id"], "ingredient_name": "Basmati Rice", "ordered_quantity": 40, "unit": "kg", "unit_price": 75}],
            },
        ).json()
        c.post(f"/api/v1/purchase-orders/{po['id']}/submit", headers=mgr_h)
        assert c.post(f"/api/v1/purchase-orders/{po['id']}/approve", headers=cook_h).status_code == 403
        c.post(f"/api/v1/purchase-orders/{po['id']}/approve", headers=mgr_h)
        c.post(f"/api/v1/purchase-orders/{po['id']}/dispatch", headers=mgr_h)
        recv = c.post(
            f"/api/v1/purchase-orders/{po['id']}/receive",
            headers=mgr_h,
            json={"delivered_on_time": True, "items": [{"ingredient_id": rice["id"], "received_quantity": 40, "expiry_date": (today + timedelta(days=120)).isoformat()}]},
        )
        assert recv.status_code == 200, recv.text
        assert recv.json()["status"] == "RECEIVED"

        # Verify Inventory now has 2 + 40 = 42 kg Basmati Rice!
        inv_sum = c.get("/api/v1/inventory/summary", headers=mgr_h).json()
        rice_sum = next(s for s in inv_sum if s["ingredient_id"] == rice["id"])
        assert Decimal(rice_sum["usable_quantity"]) == Decimal("42")

        # 8. Tenant Isolation Verification: Second Independent Pushcart Business
        cart = c.post(
            "/api/v1/auth/register-business",
            json={
                "full_name": "Cart Owner",
                "email": f"e2e-cart-{suffix}@kim-demo.com",
                "password": "CartPassword123!",
                "business_name": f"Cart {suffix}",
                "business_type": "PUSHCART",
            },
        ).json()
        cart_h = {
            "Authorization": f"Bearer {cart['access_token']}",
            "X-Tenant-ID": cart["tenants"][0]["id"],
            "X-Location-ID": cart["tenants"][0]["locations"][0]["id"],
        }
        assert c.get("/api/v1/ingredients", headers=cart_h).json() == []
        assert c.get("/api/v1/vendors", headers=cart_h).json() == []
        assert c.get("/api/v1/purchase-orders", headers=cart_h).json() == []
        assert c.get("/api/v1/sales", headers=cart_h).json() == []

        print("E2E_VERIFICATION_PASSED: All 8 microservices + API Gateway integrated end-to-end!")


def main() -> None:
    procs: list[tuple[str, subprocess.Popen[bytes]]] = []
    try:
        for name, cwd, port in SERVICES:
            env = os.environ.copy()
            env["PYTHONPATH"] = str(cwd)
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                cwd=str(cwd),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            procs.append((name, proc))

        with httpx.Client(timeout=5.0) as hc:
            for name, _, port in SERVICES:
                _wait_for_health(hc, f"http://127.0.0.1:{port}/health", name)

        run_e2e_suite()
    finally:
        for _, proc in procs:
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
        for _, proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
