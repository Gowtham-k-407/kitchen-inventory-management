"""Seeds clearly labelled DEMO data for showcasing KIM (Pushcart + Multi-Branch Chain)."""
from datetime import date, timedelta
import httpx

GATEWAY_URL = "http://127.0.0.1:8000"


def main() -> None:
    with httpx.Client(base_url=GATEWAY_URL, timeout=15.0) as client:
        # 1. Demo Multi-Branch Restaurant Chain
        chain = client.post(
            "/api/v1/auth/register-business",
            json={
                "full_name": "Demo Chain Owner",
                "email": "demo-chain@kim-demo.com",
                "password": "DemoPassword123!",
                "business_name": "[DEMO] Royal Spice Kitchens",
                "business_type": "CHAIN",
                "initial_location_name": "Downtown Flagship",
            },
        )
        if chain.status_code == 201:
            data = chain.json()
            token = data["access_token"]
            tid = data["tenants"][0]["id"]
            lid = data["tenants"][0]["locations"][0]["id"]
            h = {"Authorization": f"Bearer {token}", "X-Tenant-ID": tid, "X-Location-ID": lid}

            client.post(
                f"/api/v1/tenants/{tid}/locations",
                headers=h,
                json={"location_name": "Airport Cloud Kitchen", "location_type": "CLOUD_KITCHEN"},
            )
            rice = client.post("/api/v1/ingredients", headers=h, json={"name": "Basmati Rice", "default_unit": "kg"}).json()
            chicken = client.post("/api/v1/ingredients", headers=h, json={"name": "Chicken", "default_unit": "kg"}).json()
            masala = client.post("/api/v1/ingredients", headers=h, json={"name": "Chicken 65 Masala", "default_unit": "kg"}).json()

            client.post("/api/v1/dishes/seed-starter-catalogue", headers=h, json={})
            today = date.today()
            client.post("/api/v1/stock/batches", headers=h, json={"ingredient_id": rice["id"], "quantity": 15, "unit": "kg", "unit_cost": 80, "expiry_date": (today + timedelta(days=90)).isoformat()})
            client.post("/api/v1/stock/batches", headers=h, json={"ingredient_id": chicken["id"], "quantity": 8, "unit": "kg", "unit_cost": 220, "expiry_date": (today + timedelta(days=4)).isoformat()})
            client.post("/api/v1/stock/batches", headers=h, json={"ingredient_id": masala["id"], "quantity": 0.6, "unit": "kg", "unit_cost": 400, "expiry_date": (today + timedelta(days=2)).isoformat()})
            print("[DEMO] Seeded Royal Spice Kitchens (demo-chain@kim-demo.com / DemoPassword123!)")
        else:
            print(f"[SKIP] Demo chain already exists or failed ({chain.status_code})")

        # 2. Demo Pushcart Business
        cart = client.post(
            "/api/v1/auth/register-business",
            json={
                "full_name": "Demo Cart Operator",
                "email": "demo-cart@kim-demo.com",
                "password": "DemoPassword123!",
                "business_name": "[DEMO] Corner Chaat Cart",
                "business_type": "PUSHCART",
            },
        )
        if cart.status_code == 201:
            print("[DEMO] Seeded Corner Chaat Cart (demo-cart@kim-demo.com / DemoPassword123!)")


if __name__ == "__main__":
    main()
