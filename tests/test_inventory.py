"""
Automated API tests for the Inventory Management Service.
Uses FastAPI's built-in TestClient (backed by httpx) so no running server is needed.

Run:
    pytest tests/ -v
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.mock_data import MOCK_INVENTORY, INVENTORY_BY_ID

# ---------------------------------------------------------------------------
# Shared test client
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def client() -> TestClient:
    """Create a reusable test client for all tests in this module."""
    return TestClient(app)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

class TestHealthCheck:
    def test_health_returns_200(self, client: TestClient):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_body(self, client: TestClient):
        response = client.get("/health")
        assert response.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# GET /api/v1/inventory
# ---------------------------------------------------------------------------

class TestGetAllInventory:
    def test_returns_200(self, client: TestClient):
        response = client.get("/api/v1/inventory")
        assert response.status_code == 200

    def test_returns_list(self, client: TestClient):
        response = client.get("/api/v1/inventory")
        data = response.json()
        assert isinstance(data, list)

    def test_returns_all_items(self, client: TestClient):
        response = client.get("/api/v1/inventory")
        assert len(response.json()) == len(MOCK_INVENTORY)

    def test_item_has_required_fields(self, client: TestClient):
        response = client.get("/api/v1/inventory")
        item = response.json()[0]
        required_fields = {"id", "name", "category", "price", "quantity", "available"}
        assert required_fields.issubset(item.keys())

    def test_content_type_is_json(self, client: TestClient):
        response = client.get("/api/v1/inventory")
        assert "application/json" in response.headers["content-type"]


# ---------------------------------------------------------------------------
# GET /api/v1/inventory/{item_id}
# ---------------------------------------------------------------------------

class TestGetInventoryItemById:
    def test_returns_200_for_valid_id(self, client: TestClient):
        response = client.get("/api/v1/inventory/ITEM-001")
        assert response.status_code == 200

    def test_returns_correct_item(self, client: TestClient):
        response = client.get("/api/v1/inventory/ITEM-001")
        item = response.json()
        assert item["id"] == "ITEM-001"
        assert item["name"] == "MacBook Pro M4"

    def test_item_fields_match_mock_data(self, client: TestClient):
        """Validate that every field returned by the API matches mock data."""
        for item_id, expected in INVENTORY_BY_ID.items():
            response = client.get(f"/api/v1/inventory/{item_id}")
            assert response.status_code == 200, f"Expected 200 for {item_id}"
            data = response.json()
            assert data["id"] == expected.id
            assert data["price"] == expected.price
            assert data["quantity"] == expected.quantity
            assert data["available"] == expected.available

    def test_returns_404_for_unknown_id(self, client: TestClient):
        response = client.get("/api/v1/inventory/ITEM-999")
        assert response.status_code == 404

    def test_404_response_has_error_body(self, client: TestClient):
        response = client.get("/api/v1/inventory/ITEM-999")
        detail = response.json()["detail"]
        assert detail["code"] == "ITEM_NOT_FOUND"
        assert "ITEM-999" in detail["message"]

    def test_returns_404_for_empty_looking_id(self, client: TestClient):
        response = client.get("/api/v1/inventory/DOES-NOT-EXIST")
        assert response.status_code == 404

    def test_out_of_stock_item_has_available_false(self, client: TestClient):
        """ITEM-003 has quantity=0 and should be marked available=False."""
        response = client.get("/api/v1/inventory/ITEM-003")
        assert response.status_code == 200
        assert response.json()["available"] is False


# ---------------------------------------------------------------------------
# OpenAPI / Docs endpoints
# ---------------------------------------------------------------------------

class TestOpenAPIEndpoints:
    def test_openapi_json_returns_200(self, client: TestClient):
        response = client.get("/openapi.json")
        assert response.status_code == 200

    def test_openapi_json_has_correct_version(self, client: TestClient):
        schema = client.get("/openapi.json").json()
        # FastAPI generates OpenAPI 3.x; version string starts with "3."
        assert schema["openapi"].startswith("3.")

    def test_openapi_json_has_inventory_paths(self, client: TestClient):
        schema = client.get("/openapi.json").json()
        paths = schema.get("paths", {})
        assert "/api/v1/inventory" in paths
        assert "/api/v1/inventory/{item_id}" in paths

    def test_docs_returns_200(self, client: TestClient):
        response = client.get("/docs")
        assert response.status_code == 200
