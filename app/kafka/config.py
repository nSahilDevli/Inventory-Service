"""Kafka configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class KafkaSettings:
    bootstrap_servers: str
    stock_topic: str
    low_stock_topic: str
    consumer_group_id: str
    outbox_batch_size: int
    outbox_poll_interval_seconds: float
    producer_max_attempts: int
    producer_retry_backoff_seconds: float
    producer_max_attempts: int
    producer_retry_backoff_seconds: float



def load_kafka_settings() -> KafkaSettings:
    return KafkaSettings(
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        stock_topic=os.getenv("KAFKA_STOCK_TOPIC", "inventory.stock.events"),
        low_stock_topic=os.getenv("KAFKA_LOW_STOCK_TOPIC", "inventory.stock.low"),
        consumer_group_id=os.getenv("KAFKA_CONSUMER_GROUP_ID", "inventory-service"),
        outbox_batch_size=int(os.getenv("KAFKA_OUTBOX_BATCH_SIZE", "100")),
        outbox_poll_interval_seconds=float(os.getenv("KAFKA_OUTBOX_POLL_INTERVAL_SECONDS", "1.0")),
        producer_max_attempts=int(os.getenv("KAFKA_PRODUCER_MAX_ATTEMPTS", "3")),
        producer_retry_backoff_seconds=float(os.getenv("KAFKA_PRODUCER_RETRY_BACKOFF_SECONDS", "0.5")),
    )
