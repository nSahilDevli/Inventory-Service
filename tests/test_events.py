from tests.assertions import events_for


def test_stock_created_event_payload(client, seed_position, db_session):
    events = events_for(db_session, "inventory.stock.created")
    assert events
    payload = events[-1].payload
    assert payload["eventType"] == "inventory.stock.created"
    assert payload["productId"]
    assert payload["onHand"] >= 0
    assert events[-1].topic == "inventory.stock.events"