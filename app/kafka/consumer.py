import json
import logging
from collections.abc import Callable
from threading import Event
from typing import Any

from confluent_kafka import Consumer, KafkaException

logger = logging.getLogger(__name__)


class KafkaEventConsumer:

    def __init__(
        self,
        bootstrap_servers: str,
        group_id: str,
        topics: list[str],
        handler: Callable[[dict[str, Any]], None] | None = None,
    ):
        self.consumer = Consumer({
            "bootstrap.servers": bootstrap_servers,
            "group.id": group_id,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        })

        self.consumer.subscribe(topics)
        self._handler = handler or self.handle_event
        self._processed_ids: set[str] = set()

    def consume(self, stop_event: Event | None = None):
        stop_event = stop_event or Event()
        try:
            while not stop_event.is_set():
                message = self.consumer.poll(1.0)

                if message is None:
                    continue

                if message.error():
                    logger.error("Kafka error: %s", message.error())
                    continue

                try:
                    event = json.loads(message.value().decode("utf-8"))
                except Exception:
                    logger.exception("Malformed Kafka payload. Committing offset to skip poison message")
                    self.consumer.commit(message=message)
                    continue

                event_id = str(event.get("eventId") or "")
                if event_id and event_id in self._processed_ids:
                    logger.info("Duplicate event skipped: %s", event_id)
                    self.consumer.commit(message=message)
                    continue

                logger.info(
                    "Received event: %s",
                    event.get("eventType")
                )

                self._handler(event)
                if event_id:
                    self._processed_ids.add(event_id)

                self.consumer.commit(message=message)

        except KeyboardInterrupt:
            logger.info("Consumer stopped")

        except Exception:
            logger.exception("Consumer failed")
            raise

        finally:
            self.consumer.close()

    def handle_event(self, event: dict[str, Any]):
        event_type = event.get("eventType")

        if event_type == "inventory.stock.created":
            logger.info("Stock created: %s", event)

        elif event_type == "inventory.stock.updated":
            logger.info("Stock updated: %s", event)

        elif event_type == "inventory.stock.low":
            logger.info("Low stock alert: %s", event)

        else:
            logger.warning("Unknown event type: %s", event_type)
