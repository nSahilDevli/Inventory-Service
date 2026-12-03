from app.schemas import PaginatedStockPositions, StockPosition
from tests.assertions import assert_json_response, assert_problem, events_for


def test_create_position_and_list(client, seed_warehouse):
    created = assert_json_response(
        client.post(
            "/api/v1/inventory",
            json={
                "positions": [
                    {
                        "productId": "PROD-1",
                        "warehouseId": seed_warehouse,
                        "onHand": 100,
                        "reorderPoint": 15,
                    }
                ]
            },
        ),
        201,
        list[StockPosition],
    )
    assert created[0].available == 100
    assert created[0].stock_status.value == "NORMAL"

    page = assert_json_response(
        client.get("/api/v1/inventory", params={"productId": "PROD-1"}),
        200,
        PaginatedStockPositions,
    )
    assert page.pagination.total_records >= 1


def test_delete_position_requires_empty(client, seed_position, db_session):
    pid, wid = seed_position
    problem = assert_problem(
        client.request(
            "DELETE",
            "/api/v1/inventory",
            json={"positions": [{"productId": pid, "warehouseId": wid}]},
        ),
        409,
    )
    assert problem.status == 409
    assert events_for(db_session, "inventory.stock.created")