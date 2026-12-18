from decimal import Decimal
import uuid

from fastapi.testclient import TestClient

from tests.conftest import FakeAuthzPolicy, mint_test_jwt


def test_starter_catalogue_versioning_and_requirement_math(
    client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    user_a = uuid.uuid4()
    cook_a = uuid.uuid4()
    user_b = uuid.uuid4()

    auth_policy.grant(user_a, tenant_a, {"recipe.read", "recipe.create", "recipe.update"})
    auth_policy.grant(cook_a, tenant_a, {"recipe.read"})
    auth_policy.grant(user_b, tenant_b, {"recipe.read", "recipe.create"})

    headers_a = {"Authorization": f"Bearer {mint_test_jwt(user_a)}", "X-Tenant-ID": str(tenant_a)}
    cook_headers = {"Authorization": f"Bearer {mint_test_jwt(cook_a)}", "X-Tenant-ID": str(tenant_a)}
    headers_b = {"Authorization": f"Bearer {mint_test_jwt(user_b)}", "X-Tenant-ID": str(tenant_b)}

    rice_id = uuid.uuid4()
    chicken_id = uuid.uuid4()

    seeded = client.post(
        "/api/v1/dishes/seed-starter-catalogue",
        headers=headers_a,
        json={"ingredient_ids_by_name": {"Basmati Rice": str(rice_id), "Chicken": str(chicken_id)}},
    )
    assert seeded.status_code == 200, seeded.text
    dishes = seeded.json()
    assert len(dishes) == 6
    assert all(d["is_starter_sample"] is True for d in dishes)

    # Tenant B cannot see Tenant A's seeded dishes
    assert client.get("/api/v1/dishes", headers=headers_b).json() == []

    # Cook cannot customize recipe (403)
    biryani = next(d for d in dishes if d["name"] == "Chicken Biryani")
    fried_rice = next(d for d in dishes if d["name"] == "Fried Rice")
    assert (
        client.post(
            f"/api/v1/dishes/{biryani['id']}/recipes",
            headers=cook_headers,
            json={
                "notes": "Unauthorized tweak",
                "ingredients": [
                    {
                        "ingredient_id": str(rice_id),
                        "ingredient_name": "Basmati Rice",
                        "quantity_per_serving": 0.3,
                        "unit": "kg",
                    }
                ],
            },
        ).status_code
        == 403
    )

    # Customize Biryani recipe to v2 (uses 300g rice + 0% wastage, 0.25kg chicken + 0% wastage)
    v2 = client.post(
        f"/api/v1/dishes/{biryani['id']}/recipes",
        headers=headers_a,
        json={
            "notes": "House special v2",
            "ingredients": [
                {
                    "ingredient_id": str(rice_id),
                    "ingredient_name": "Basmati Rice",
                    "quantity_per_serving": 300,
                    "unit": "g",
                    "wastage_percent": 0,
                },
                {
                    "ingredient_id": str(chicken_id),
                    "ingredient_name": "Chicken",
                    "quantity_per_serving": 0.25,
                    "unit": "kg",
                    "wastage_percent": 0,
                },
            ],
        },
    )
    assert v2.status_code == 201
    assert v2.json()["version"] == 2
    assert v2.json()["is_active"] is True

    versions = client.get(f"/api/v1/dishes/{biryani['id']}/recipes", headers=cook_headers).json()
    assert len(versions) == 2
    assert versions[0]["version"] == 2 and versions[0]["is_active"] is True
    assert versions[1]["version"] == 1 and versions[1]["is_active"] is False

    # Calculate requirements for 100 Biryani (300g rice each = 30000g = 30kg) + 50 Fried Rice (0.20kg * 1.02 * 50 = 10.2kg)
    calc = client.post(
        "/api/v1/recipes/calculate-requirements",
        headers=cook_headers,
        json={
            "dishes": [
                {"dish_id": biryani["id"], "servings": 100},
                {"dish_id": fried_rice["id"], "servings": 50},
            ]
        },
    )
    assert calc.status_code == 200, calc.text
    reqs = {r["ingredient_name"]: Decimal(r["required_quantity"]) for r in calc.json()}
    # Biryani v2 rice is in 'g' (300g * 100 = 30000g) + Fried Rice rice is in 'kg' (10.2kg = 10200g) => 40200g
    assert reqs["Basmati Rice"] == Decimal("40200")
    assert reqs["Chicken"] == Decimal("25")
