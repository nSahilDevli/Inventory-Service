"""Optional generic Kafka consumer runner for inventory service dependencies."""

from __future__ import annotations

import logging
import os
from threading import Event

from app.kafka.config import load_kafka_settings
from app.kafka.consumer import KafkaEventConsumer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



def main() -> None:
    settings = load_kafka_settings()
    topics = [
        topic.strip()
        for topic in os.getenv("KAFKA_CONSUMER_TOPICS", "").split(",")
        if topic.strip()
    ]
    if not topics:
        raise RuntimeError("KAFKA_CONSUMER_TOPICS is empty. Set comma-separated topics to consume.")

    consumer = KafkaEventConsumer(
        bootstrap_servers=settings.bootstrap_servers,
        group_id=settings.consumer_group_id,
        topics=topics,
    )

    stop_event = Event()
    logger.info("Starting Kafka consumer for topics: %s", topics)
    consumer.consume(stop_event=stop_event)


if __name__ == "__main__":
    main()
