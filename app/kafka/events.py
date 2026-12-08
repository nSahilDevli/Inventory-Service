"""Typed Kafka event contracts for inventory domain events."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class InventoryEventType(str, Enum):
    STOCK_CREATED = "inventory.stock.created"
    STOCK_UPDATED = "inventory.stock.updated"
    STOCK_ADJUSTED = "inventory.stock.adjusted"
    STOCK_RESERVED = "inventory.stock.reserved"
    STOCK_RELEASED = "inventory.stock.released"
    STOCK_DEDUCTED = "inventory.stock.deducted"
    STOCK_LOW = "inventory.stock.low"


class InventoryEventBase(BaseModel):
    eventId: UUID = Field(default_factory=uuid4)
    eventType: InventoryEventType
    eventVersion: str = "1.0"
    occurredAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"use_enum_values": True}


class StockCreatedEvent(InventoryEventBase):
    eventType: Literal[InventoryEventType.STOCK_CREATED] = InventoryEventType.STOCK_CREATED
    productId: str
    warehouseId: str
    onHand: int
    reserved: int
    available: int
    reorderPoint: int
    stockStatus: str


class StockUpdatedEvent(InventoryEventBase):
    eventType: Literal[InventoryEventType.STOCK_UPDATED] = InventoryEventType.STOCK_UPDATED
    productId: str
    warehouseId: str
    onHand: int
    reserved: int
    available: int
    reorderPoint: int
    stockStatus: str


class StockAdjustedEvent(InventoryEventBase):
    eventType: Literal[InventoryEventType.STOCK_ADJUSTED] = InventoryEventType.STOCK_ADJUSTED
    productId: str
    warehouseId: str
    delta: int
    reason: str
    onHand: int
    reserved: int
    available: int
    stockStatus: str


class ReservationEventLine(BaseModel):
    productId: str
    warehouseId: str
    quantity: int
    onHand: int
    reserved: int
    available: int


class StockReservedEvent(InventoryEventBase):
    eventType: Literal[InventoryEventType.STOCK_RESERVED] = InventoryEventType.STOCK_RESERVED
    reservationId: str
    orderId: str
    lines: list[ReservationEventLine] = Field(..., min_length=1, max_length=100)


class StockReleasedEvent(InventoryEventBase):
    eventType: Literal[InventoryEventType.STOCK_RELEASED] = InventoryEventType.STOCK_RELEASED
    reservationId: str
    orderId: str
    lines: list[ReservationEventLine] = Field(..., min_length=1, max_length=100)


class StockDeductedEvent(InventoryEventBase):
    eventType: Literal[InventoryEventType.STOCK_DEDUCTED] = InventoryEventType.STOCK_DEDUCTED
    reservationId: str
    orderId: str
    lines: list[ReservationEventLine] = Field(..., min_length=1, max_length=100)


class StockLowEvent(InventoryEventBase):
    eventType: Literal[InventoryEventType.STOCK_LOW] = InventoryEventType.STOCK_LOW
    productId: str
    warehouseId: str
    available: int
    reorderPoint: int
    stockStatus: str


InventoryEvent = (
    StockCreatedEvent
    | StockUpdatedEvent
    | StockAdjustedEvent
    | StockReservedEvent
    | StockReleasedEvent
    | StockDeductedEvent
    | StockLowEvent
)
