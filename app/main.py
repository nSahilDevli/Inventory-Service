"""Inventory Service REST API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.db import init_db
from app.errors import DomainError, domain_error_handler, validation_error_handler
from app.routers import inventory, reservations, warehouses


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Inventory Service API",
    version="1.0.0",
    separate_input_output_schemas=False,
    description=(
        "Stock, reservations, warehouses, and low-stock tracking for the Order service. "
        "Data is persisted in Neon Postgres. Inventory events are written to an outbox table "
        "for Kafka publication."
    ),
    lifespan=lifespan,
    openapi_tags=[
        {"name": "Warehouses", "description": "Warehouse locations that own stock"},
        {"name": "Inventory", "description": "Stock positions, availability, and adjustments"},
        {"name": "Reservations", "description": "Hold, release, and deduct stock for an order"},
        {"name": "Health", "description": "Service health checks"},
    ],
)

app.add_exception_handler(DomainError, domain_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

app.include_router(warehouses.router, prefix="/api/v1")
app.include_router(inventory.router, prefix="/api/v1")
app.include_router(reservations.router, prefix="/api/v1")


@app.get("/health", tags=["Health"], summary="Health check")
def health_check() -> dict[str, str]:
    return {"status": "ok"}