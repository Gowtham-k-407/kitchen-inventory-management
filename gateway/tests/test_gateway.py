from fastapi.testclient import TestClient

from app.main import app, resolve_upstream


def test_resolve_upstream_routes() -> None:
    assert resolve_upstream("/api/v1/auth/login") is not None
    assert resolve_upstream("/api/v1/inventory/batches") is not None
    assert resolve_upstream("/api/v1/recipes/dishes") is not None
    assert resolve_upstream("/api/v1/forecasts/run") is not None
    assert resolve_upstream("/api/v1/unknown/path") is None


def test_gateway_health_and_unknown_route() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    not_found = client.get("/api/v1/nonexistent")
    assert not_found.status_code == 404
    assert not_found.json()["code"] == "NOT_FOUND"
