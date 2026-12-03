from app.schemas import Reservation, StockPosition
from tests.assertions import assert_json_response, assert_problem, events_for


def test_reserve_commit_release_flow(client, seed_position, db_session):
    pid, wid = seed_position
    reservation = assert_json_response(
        client.post(
            "/api/v1/reservations",
            headers={"Idempotency-Key": "order-1"},
            json={
                "orderId": "ORD-1",
                "lines": [{"productId": pid, "warehouseId": wid, "quantity": 3}],
            },
        ),
        201,
        Reservation,
    )
    assert reservation.status.value == "RESERVED"
    pos = assert_json_response(
        client.get(
            "/api/v1/inventory",
            params={"productId": pid, "warehouseId": wid, "limit": 1},
        ),
        200,
    )
    assert pos["positions"][0]["reserved"] == 3

    replay = assert_json_response(
        client.post(
            "/api/v1/reservations",
            headers={"Idempotency-Key": "order-1"},
            json={
                "orderId": "ORD-1",
                "lines": [{"productId": pid, "warehouseId": wid, "quantity": 3}],
            },
        ),
        200,
        Reservation,
    )
    assert replay.reservation_id == reservation.reservation_id
    assert len(events_for(db_session, "inventory.stock.reserved")) == 1

    committed = assert_json_response(
        client.post(f"/api/v1/reservations/{reservation.reservation_id}/commit"),
        200,
        Reservation,
    )
    assert committed.status.value == "COMMITTED"
    assert events_for(db_session, "inventory.stock.deducted")


def test_reserve_short_line_409(client, seed_position):
    pid, wid = seed_position
    problem = assert_problem(
        client.post(
            "/api/v1/reservations",
            headers={"Idempotency-Key": "order-short"},
            json={
                "orderId": "ORD-SHORT",
                "lines": [{"productId": pid, "warehouseId": wid, "quantity": 500}],
            },
        ),
        409,
    )
    assert any(e.product_id == pid for e in (problem.errors or []))


def test_release_after_reserve(client, seed_position):
    pid, wid = seed_position
    reservation = assert_json_response(
        client.post(
            "/api/v1/reservations",
            headers={"Idempotency-Key": "order-rel"},
            json={
                "orderId": "ORD-REL",
                "lines": [{"productId": pid, "warehouseId": wid, "quantity": 2}],
            },
        ),
        201,
        Reservation,
    )
    released = assert_json_response(
        client.delete(f"/api/v1/reservations/{reservation.reservation_id}"),
        200,
        Reservation,
    )
    assert released.status.value == "RELEASED"


def test_multi_line_reservation(client, seed_warehouse):
    client.post(
        "/api/v1/inventory",
        json={
            "positions": [
                {
                    "productId": f"PROD-{i}",
                    "warehouseId": seed_warehouse,
                    "onHand": 20,
                    "reorderPoint": 2,
                }
                for i in range(20)
            ]
        },
    )
    lines = [
        {"productId": f"PROD-{i}", "warehouseId": seed_warehouse, "quantity": 1}
        for i in range(20)
    ]
    reservation = assert_json_response(
        client.post(
            "/api/v1/reservations",
            headers={"Idempotency-Key": "order-20"},
            json={"orderId": "ORD-20", "lines": lines},
        ),
        201,
        Reservation,
    )
    assert len(reservation.lines) == 20