"""Transactional outbox publisher for inventory events."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.kafka.producer import KafkaEventProducer
from app.models import InventoryEventRow


class OutboxPublisher:
    def __init__(
        self,
        *,
        session_factory: Callable[[], Session],
        producer: KafkaEventProducer,
        max_retry_delay_seconds: int = 60,
    ) -> None:
        self._session_factory = session_factory
        self._producer = producer
        self._max_retry_delay_seconds = max_retry_delay_seconds

    def _retry_delay_seconds(self, attempts: int) -> int:
        return min(self._max_retry_delay_seconds, 2 ** max(0, attempts - 1))

    def publish_once(self, *, batch_size: int = 100) -> int:
        now = datetime.now(timezone.utc)
        published_count = 0

        with self._session_factory() as session:
            rows = list(
                session.scalars(
                    select(InventoryEventRow)
                    .where(InventoryEventRow.published_at.is_(None))
                    .where(InventoryEventRow.next_attempt_at <= now)
                    .order_by(InventoryEventRow.occurred_at)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
            )

            for row in rows:
                row.processing_started_at = now
                row.publish_attempts += 1

                try:
                    self._producer.publish(
                        topic=row.topic,
                        key=row.message_key,
                        payload=row.payload,
                    )
                except Exception as exc:
                    delay = self._retry_delay_seconds(row.publish_attempts)
                    row.processing_started_at = None
                    row.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
                    row.last_error = str(exc)
                else:
                    published_count += 1
                    row.processing_started_at = None
                    row.published_at = datetime.now(timezone.utc)
                    row.last_error = None

            session.commit()

        return published_count
