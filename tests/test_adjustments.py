from app.schemas import StockPosition
from tests.assertions import assert_json_response, assert_problem


def test_adjustment_receipt(client, seed_position):
    pid, wid = seed_position
    updated = assert_json_response(
        client.post(
            "/api/v1/inventory/adjustments",
            json={
                "adjustments": [
                    {
                        "productId": pid,
                        "warehouseId": wid,
                        "delta": 10,
                        "reason": "RECEIPT",
                    }
                ]
            },
        ),
        200,
        list[StockPosition],
    )
    assert updated[0].on_hand == 60


def test_adjustment_below_reserved(client, seed_position):
    pid, wid = seed_position
    client.post(
        "/api/v1/reservations",
        headers={"Idempotency-Key": "adj-hold"},
        json={
            "orderId": "ORD-ADJ",
            "lines": [{"productId": pid, "warehouseId": wid, "quantity": 40}],
        },
    )
    problem = assert_problem(
        client.post(
            "/api/v1/inventory/adjustments",
            json={
                "adjustments": [
                    {
                        "productId": pid,
                        "warehouseId": wid,
                        "delta": -30,
                        "reason": "DAMAGE",
                    }
                ]
            },
        ),
        409,
    )
    assert problem.errors