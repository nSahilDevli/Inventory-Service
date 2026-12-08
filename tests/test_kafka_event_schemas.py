import pytest
from pydantic import ValidationError

from app.kafka.events import (
    StockAdjustedEvent,
    StockCreatedEvent,
    StockLowEvent,
    StockReservedEvent,
)


def test_stock_created_event_requires_core_fields():
    event = StockCreatedEvent(
        productId="PROD-1",
        warehouseId="WH-1",
        onHand=10,
        reserved=1,
        available=9,
        reorderPoint=3,
        stockStatus="NORMAL",
    )
    payload = event.model_dump(mode="json")
    assert payload["eventId"]
    assert payload["eventType"] == "inventory.stock.created"
    assert payload["eventVersion"] == "1.0"
    assert payload["occurredAt"]


def test_reservation_event_line_validation():
    with pytest.raises(ValidationError):
        StockReservedEvent(
            reservationId="RSV-1",
            orderId="ORD-1",
            lines=[],
        )


def test_adjusted_and_low_event_shapes():
    adjusted = StockAdjustedEvent(
        productId="PROD-1",
        warehouseId="WH-1",
        delta=-2,
        reason="DAMAGE",
        onHand=8,
        reserved=1,
        available=7,
        stockStatus="LOW_STOCK",
    )
    low = StockLowEvent(
        productId="PROD-1",
        warehouseId="WH-1",
        available=0,
        reorderPoint=3,
        stockStatus="OUT_OF_STOCK",
    )
    assert adjusted.eventType == "inventory.stock.adjusted"
    assert low.eventType == "inventory.stock.low"
