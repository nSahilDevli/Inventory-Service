from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from app.kafka.outbox_publisher import OutboxPublisher


class _Session:
    def __init__(self, rows):
        self.rows = rows
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def scalars(self, _stmt):
        return self.rows

    def commit(self):
        self.committed = True


class _ProducerOK:
    def __init__(self):
        self.published = []

    def publish(self, *, topic, key, payload):
        self.published.append((topic, key, payload))


class _ProducerFail:
    def publish(self, *, topic, key, payload):
        raise RuntimeError("delivery failed")


def _row():
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        topic="inventory.stock.events",
        message_key="PROD-1",
        payload={"eventType": "inventory.stock.created"},
        occurred_at=now,
        published_at=None,
        publish_attempts=0,
        next_attempt_at=now,
        processing_started_at=None,
        last_error=None,
    )


def test_outbox_publisher_marks_published_after_success():
    row = _row()
    session = _Session([row])
    producer = _ProducerOK()
    publisher = OutboxPublisher(session_factory=lambda: session, producer=producer)

    published_count = publisher.publish_once(batch_size=10)

    assert published_count == 1
    assert session.committed is True
    assert row.published_at is not None
    assert row.last_error is None
    assert row.publish_attempts == 1


def test_outbox_publisher_schedules_retry_after_failure():
    row = _row()
    session = _Session([row])
    publisher = OutboxPublisher(session_factory=lambda: session, producer=_ProducerFail())

    published_count = publisher.publish_once(batch_size=10)

    assert published_count == 0
    assert session.committed is True
    assert row.published_at is None
    assert row.last_error == "delivery failed"
    assert row.publish_attempts == 1
    assert row.next_attempt_at > datetime.now(timezone.utc)
