from sqlalchemy import select

from app.models import InventoryEventRow
from tests.assertions import events_for


def test_stock_created_event_payload(client, seed_position, db_session):
    events = events_for(db_session, "inventory.stock.created")
    assert events
    payload = events[-1].payload
    assert payload["eventType"] == "inventory.stock.created"
    assert payload["eventVersion"] == "1.0"
    assert payload["productId"]
    assert payload["onHand"] >= 0
    assert events[-1].topic == "inventory.stock.events"


def test_adjustment_writes_adjusted_and_updated_events(client, seed_position, db_session):
    pid, wid = seed_position
    response = client.post(
        "/api/v1/inventory/adjustments",
        json={
            "adjustments": [
                {
                    "productId": pid,
                    "warehouseId": wid,
                    "delta": -5,
                    "reason": "CYCLE_COUNT",
                }
            ]
        },
    )
    assert response.status_code == 200

    adjusted = events_for(db_session, "inventory.stock.adjusted")
    updated = events_for(db_session, "inventory.stock.updated")
    assert adjusted
    assert updated
    assert adjusted[-1].payload["productId"] == pid
    assert updated[-1].payload["warehouseId"] == wid


def test_reorder_point_transition_emits_low_topic_event(client, seed_position, db_session):
    pid, wid = seed_position
    response = client.put(
        "/api/v1/inventory",
        json={
            "positions": [
                {
                    "productId": pid,
                    "warehouseId": wid,
                    "reorderPoint": 60,
                }
            ]
        },
    )
    assert response.status_code == 200

    low_events = events_for(db_session, "inventory.stock.low")
    assert low_events
    assert low_events[-1].topic == "inventory.stock.low"


def test_reservation_events_use_order_id_key(client, seed_position, db_session):
    pid, wid = seed_position
    create = client.post(
        "/api/v1/reservations",
        headers={"Idempotency-Key": "evt-order-1"},
        json={
            "orderId": "ORD-EVT-1",
            "lines": [{"productId": pid, "warehouseId": wid, "quantity": 2}],
        },
    )
    assert create.status_code == 201
    reservation_id = create.json()["reservationId"]

    commit = client.post(f"/api/v1/reservations/{reservation_id}/commit")
    assert commit.status_code == 200

    reserved = events_for(db_session, "inventory.stock.reserved")
    deducted = events_for(db_session, "inventory.stock.deducted")
    assert reserved[-1].message_key == "ORD-EVT-1"
    assert deducted[-1].message_key == "ORD-EVT-1"


def test_outbox_rows_start_as_unpublished(client, seed_position, db_session):
    rows = list(db_session.scalars(select(InventoryEventRow).order_by(InventoryEventRow.occurred_at)).all())
    assert rows
    assert rows[-1].published_at is None