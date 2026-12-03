"""Kafka-shaped event outbox writes."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import InventoryEventRow

TOPIC = "inventory.stock.events"


def publish_event(session: Session, *, message_key: str, event_type: str, payload: dict) -> None:
    event_id = payload.get("eventId") or uuid4().hex[:16]
    payload = {**payload, "eventId": event_id, "eventType": event_type}
    row = InventoryEventRow(
        event_id=event_id,
        topic=TOPIC,
        message_key=message_key,
        event_type=event_type,
        payload=payload,
        occurred_at=datetime.now(timezone.utc),
    )
    session.add(row)


def base_event_fields() -> dict:
    return {
        "eventId": uuid4().hex[:16],
        "occurredAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }