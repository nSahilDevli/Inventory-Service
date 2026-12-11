"""Run the inventory outbox publisher loop."""

from __future__ import annotations

import logging
import time

from app.db import SessionLocal
from app.kafka.config import load_kafka_settings
from app.kafka.outbox_publisher import OutboxPublisher
from app.kafka.producer import KafkaEventProducer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



def main() -> None:
    settings = load_kafka_settings()
    producer = KafkaEventProducer(
        settings.bootstrap_servers,
        max_attempts=settings.producer_max_attempts,
        retry_backoff_seconds=settings.producer_retry_backoff_seconds,
    )
    publisher = OutboxPublisher(session_factory=SessionLocal, producer=producer)

    logger.info("Starting outbox publisher")
    logger.info("Bootstrap servers: %s", settings.bootstrap_servers)

    try:
        while True:
            published = publisher.publish_once(batch_size=settings.outbox_batch_size)
            if published:
                logger.info("Published %s outbox events", published)
            time.sleep(settings.outbox_poll_interval_seconds)
    finally:
        producer.close()


if __name__ == "__main__":
    main()
