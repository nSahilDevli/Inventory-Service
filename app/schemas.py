"""Pydantic request and response models aligned with the OpenAPI contract."""

from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

BATCH_MAX = 100


class StockStatus(str, Enum):
    NORMAL = "NORMAL"
    LOW_STOCK = "LOW_STOCK"
    OUT_OF_STOCK = "OUT_OF_STOCK"


class AdjustmentReason(str, Enum):
    RECEIPT = "RECEIPT"
    CYCLE_COUNT = "CYCLE_COUNT"
    DAMAGE = "DAMAGE"
    CORRECTION = "CORRECTION"


class ReservationStatus(str, Enum):
    RESERVED = "RESERVED"
    RELEASED = "RELEASED"
    COMMITTED = "COMMITTED"


class LineError(BaseModel):
    product_id: str | None = Field(None, alias="productId")
    warehouse_id: str | None = Field(None, alias="warehouseId")
    reservation_id: str | None = Field(None, alias="reservationId")
    detail: str

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class Problem(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    errors: list[LineError] | None = None


class Warehouse(BaseModel):
    warehouse_id: str = Field(..., validation_alias="warehouseId")
    name: str

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class CreateWarehouseRequest(BaseModel):
    warehouse_id: str = Field(..., alias="warehouseId", min_length=1)
    name: str = Field(..., min_length=1)

    model_config = {"populate_by_name": True}


class CreateWarehousesRequest(BaseModel):
    warehouses: list[CreateWarehouseRequest] = Field(..., min_length=1, max_length=BATCH_MAX)


class UpdateWarehouseRequest(BaseModel):
    name: str = Field(..., min_length=1)


class WarehouseNameUpdate(BaseModel):
    warehouse_id: str = Field(..., alias="warehouseId", min_length=1)
    name: str = Field(..., min_length=1)

    model_config = {"populate_by_name": True}


class UpdateWarehousesRequest(BaseModel):
    warehouses: list[WarehouseNameUpdate] = Field(..., min_length=1, max_length=BATCH_MAX)


class WarehouseIdsRequest(BaseModel):
    warehouse_ids: list[str] = Field(..., alias="warehouseIds", min_length=1, max_length=BATCH_MAX)

    model_config = {"populate_by_name": True}


class StockPosition(BaseModel):
    product_id: str = Field(..., validation_alias="productId")
    warehouse_id: str = Field(..., validation_alias="warehouseId")
    on_hand: int = Field(..., validation_alias="onHand", ge=0)
    reserved: int = Field(..., ge=0)
    available: int = Field(..., ge=0)
    reorder_point: int = Field(..., validation_alias="reorderPoint", ge=0)
    stock_status: StockStatus = Field(..., validation_alias="stockStatus")

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class CreateStockPositionRequest(BaseModel):
    product_id: str = Field(..., alias="productId", min_length=1)
    warehouse_id: str = Field(..., alias="warehouseId", min_length=1)
    on_hand: int = Field(..., alias="onHand", ge=0)
    reorder_point: int = Field(..., alias="reorderPoint", ge=0)

    model_config = {"populate_by_name": True}


class CreateStockPositionsRequest(BaseModel):
    positions: list[CreateStockPositionRequest] = Field(..., min_length=1, max_length=BATCH_MAX)


class ReorderPointUpdate(BaseModel):
    product_id: str = Field(..., alias="productId", min_length=1)
    warehouse_id: str = Field(..., alias="warehouseId", min_length=1)
    reorder_point: int = Field(..., alias="reorderPoint", ge=0)

    model_config = {"populate_by_name": True}


class UpdateReorderPointsRequest(BaseModel):
    positions: list[ReorderPointUpdate] = Field(..., min_length=1, max_length=BATCH_MAX)


class PositionRef(BaseModel):
    product_id: str = Field(..., alias="productId", min_length=1)
    warehouse_id: str = Field(..., alias="warehouseId", min_length=1)

    model_config = {"populate_by_name": True}


class PositionRefsRequest(BaseModel):
    positions: list[PositionRef] = Field(..., min_length=1, max_length=BATCH_MAX)


class Pagination(BaseModel):
    current_page: int = Field(..., validation_alias="currentPage", ge=1)
    page_size: int = Field(..., validation_alias="pageSize", ge=1)
    total_records: int = Field(..., validation_alias="totalRecords", ge=0)
    total_pages: int = Field(..., validation_alias="totalPages", ge=0)

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class PaginatedStockPositions(BaseModel):
    positions: list[StockPosition]
    pagination: Pagination


class WarehouseAvailability(BaseModel):
    warehouse_id: str = Field(..., validation_alias="warehouseId")
    available: int = Field(..., ge=0)

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class AvailabilityResult(BaseModel):
    product_id: str = Field(..., validation_alias="productId")
    quantity: int = Field(..., ge=1)
    warehouse_id: str | None = Field(None, validation_alias="warehouseId")
    fulfillable: bool
    available_quantity: int = Field(..., validation_alias="availableQuantity", ge=0)
    warehouses: list[WarehouseAvailability]

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class AvailabilityCheckLine(BaseModel):
    product_id: str = Field(..., alias="productId", min_length=1)
    quantity: int = Field(..., ge=1)
    warehouse_id: str | None = Field(None, alias="warehouseId", min_length=1)

    model_config = {"populate_by_name": True}


class AvailabilityCheckRequest(BaseModel):
    lines: list[AvailabilityCheckLine] = Field(..., min_length=1, max_length=BATCH_MAX)


class AvailabilityLineResult(BaseModel):
    product_id: str = Field(..., validation_alias="productId")
    warehouse_id: str | None = Field(None, validation_alias="warehouseId")
    quantity: int = Field(..., ge=1)
    fulfillable: bool
    available_quantity: int = Field(..., validation_alias="availableQuantity", ge=0)

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class BasketAvailabilityResult(BaseModel):
    fulfillable: bool
    lines: list[AvailabilityLineResult]


class StockAdjustmentRequest(BaseModel):
    product_id: str = Field(..., alias="productId", min_length=1)
    warehouse_id: str = Field(..., alias="warehouseId", min_length=1)
    delta: int
    reason: AdjustmentReason

    model_config = {"populate_by_name": True}

    @field_validator("delta")
    @classmethod
    def delta_non_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("delta must not be 0")
        return value


class StockAdjustmentsRequest(BaseModel):
    adjustments: list[StockAdjustmentRequest] = Field(..., min_length=1, max_length=BATCH_MAX)


class ReservationLine(BaseModel):
    product_id: str = Field(..., alias="productId", min_length=1)
    warehouse_id: str = Field(..., alias="warehouseId", min_length=1)
    quantity: int = Field(..., ge=1)

    model_config = {"populate_by_name": True, "serialize_by_alias": True}


class CreateReservationRequest(BaseModel):
    order_id: str = Field(..., alias="orderId", min_length=1)
    lines: list[ReservationLine] = Field(..., min_length=1, max_length=BATCH_MAX)

    model_config = {"populate_by_name": True}


class ReservationIdsRequest(BaseModel):
    reservation_ids: list[str] = Field(..., alias="reservationIds", min_length=1, max_length=BATCH_MAX)

    model_config = {"populate_by_name": True}


class Reservation(BaseModel):
    reservation_id: str = Field(..., validation_alias="reservationId")
    order_id: str = Field(..., validation_alias="orderId")
    status: ReservationStatus
    lines: list[ReservationLine]

    model_config = {"populate_by_name": True, "serialize_by_alias": True}