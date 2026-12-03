from app.schemas import Warehouse
from tests.assertions import assert_json_response, assert_problem


def test_create_and_list_warehouses(client):
    body = assert_json_response(
        client.post(
            "/api/v1/warehouses",
            json={"warehouses": [{"warehouseId": "WH-A", "name": "Alpha"}]},
        ),
        201,
        list[Warehouse],
    )
    assert body[0].warehouse_id == "WH-A"
    listed = assert_json_response(client.get("/api/v1/warehouses"), 200, list[Warehouse])
    assert any(w.warehouse_id == "WH-A" for w in listed)


def test_duplicate_warehouse_409(client):
    client.post(
        "/api/v1/warehouses",
        json={"warehouses": [{"warehouseId": "WH-DUP", "name": "One"}]},
    )
    problem = assert_problem(
        client.post(
            "/api/v1/warehouses",
            json={"warehouses": [{"warehouseId": "WH-DUP", "name": "Two"}]},
        ),
        409,
    )
    assert problem.status == 409
    assert problem.errors


def test_delete_warehouse_blocked_by_position(client, seed_position):
    _, wid = seed_position
    problem = assert_problem(client.delete(f"/api/v1/warehouses/{wid}"), 409)
    assert problem.status == 409