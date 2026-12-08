"""Transactional outbox writes for inventory Kafka events."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.kafka.events import InventoryEvent
from app.models import InventoryEventRow


def append_outbox_event(
    session: Session,
    *,
    topic: str,
    message_key: str,
    event: InventoryEvent,
) -> None:
    payload = event.model_dump(mode="json")
    occurred_at = event.occurredAt
    if occurred_at.tzinfo is None:
        occurred_at = occurred_at.replace(tzinfo=timezone.utc)

    row = InventoryEventRow(
        event_id=str(event.eventId),
        topic=topic,
        message_key=message_key,
        event_type=str(event.eventType),
        payload=payload,
        occurred_at=occurred_at,
        next_attempt_at=datetime.now(timezone.utc),
    )
    session.add(row)