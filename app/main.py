
"""Inventory Service REST API."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.db import init_db, SessionLocal
from app.errors import DomainError, domain_error_handler, validation_error_handler
from app.kafka.config import load_kafka_settings
from app.kafka.producer import KafkaEventProducer
from app.kafka.outbox_publisher import OutboxPublisher
from app.routers import inventory, reservations, warehouses

logger = logging.getLogger(__name__)


async def outbox_worker(publisher: OutboxPublisher):
    """Continuously publish pending outbox events."""
    while True:
        try:
            published = await asyncio.to_thread(publisher.publish_once)

            if published:
                logger.info("Published %s outbox events", published)

        except Exception:
            logger.exception("Outbox worker failed")

        await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()

    settings = load_kafka_settings()

    producer = KafkaEventProducer(
        settings.bootstrap_servers,
        max_attempts=settings.producer_max_attempts,
        retry_backoff_seconds=settings.producer_retry_backoff_seconds,
    )

    publisher = OutboxPublisher(
        session_factory=SessionLocal,
        producer=producer,
    )

    worker_task = asyncio.create_task(outbox_worker(publisher))

    app.state.kafka_producer = producer
    app.state.outbox_publisher = publisher

    try:
        yield
    finally:
        worker_task.cancel()

        try:
            await worker_task
        except asyncio.CancelledError:
            pass

        await asyncio.to_thread(producer.close)


app = FastAPI(
    title="Inventory Service API",
    version="1.0.0",
    separate_input_output_schemas=False,
    description="Inventory service with transactional outbox and Kafka events.",
    lifespan=lifespan,
)

app.add_exception_handler(DomainError, domain_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

app.include_router(warehouses.router, prefix="/api/v1")
app.include_router(inventory.router, prefix="/api/v1")
app.include_router(reservations.router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
