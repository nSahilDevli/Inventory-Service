from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app import service
from app.schemas import (
    AvailabilityCheckRequest,
    AvailabilityResult,
    BasketAvailabilityResult,
    CreateStockPositionsRequest,
    PaginatedStockPositions,
    PositionRefsRequest,
    StockAdjustmentsRequest,
    StockPosition,
    StockStatus,
    UpdateReorderPointsRequest,
)

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.post("", status_code=201, operation_id="createStockPositions")
def create_stock_positions(
    body: CreateStockPositionsRequest, db: Session = Depends(get_db)
) -> list[StockPosition]:
    return service.create_stock_positions(db, body)


@router.get("", operation_id="listStockPositions")
def list_stock_positions(
    db: Session = Depends(get_db),
    productId: Annotated[str | None, Query(min_length=1)] = None,
    warehouseId: Annotated[str | None, Query(min_length=1)] = None,
    stockStatus: Annotated[StockStatus | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> PaginatedStockPositions:
    return service.list_stock_positions(
        db,
        product_id=productId,
        warehouse_id=warehouseId,
        stock_status_filter=stockStatus,
        page=page,
        limit=limit,
    )


@router.put("", operation_id="updateReorderPoints")
def update_reorder_points(
    body: UpdateReorderPointsRequest, db: Session = Depends(get_db)
) -> list[StockPosition]:
    return service.update_reorder_points(db, body)


@router.delete("", operation_id="deleteStockPositions")
def delete_stock_positions(
    body: PositionRefsRequest, db: Session = Depends(get_db)
) -> list[StockPosition]:
    return service.delete_stock_positions(db, body)


@router.get("/availability", operation_id="checkAvailability")
def check_availability(
    db: Session = Depends(get_db),
    productId: Annotated[str, Query(min_length=1)] = ...,
    quantity: Annotated[int, Query(ge=1)] = ...,
    warehouseId: Annotated[str | None, Query(min_length=1)] = None,
) -> AvailabilityResult:
    return service.check_availability(
        db, product_id=productId, quantity=quantity, warehouse_id=warehouseId
    )


@router.post("/availability", operation_id="checkBasketAvailability")
def check_basket_availability(
    body: AvailabilityCheckRequest, db: Session = Depends(get_db)
) -> BasketAvailabilityResult:
    return service.check_basket_availability(db, body)


@router.post("/adjustments", operation_id="adjustStock")
def adjust_stock(body: StockAdjustmentsRequest, db: Session = Depends(get_db)) -> list[StockPosition]:
    return service.adjust_stock(db, body)