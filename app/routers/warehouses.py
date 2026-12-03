from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app import service
from app.schemas import (
    CreateWarehousesRequest,
    UpdateWarehouseRequest,
    UpdateWarehousesRequest,
    Warehouse,
    WarehouseIdsRequest,
)

router = APIRouter(prefix="/warehouses", tags=["Warehouses"])


@router.post("", status_code=201, operation_id="createWarehouses")
def create_warehouses(
    body: CreateWarehousesRequest, db: Session = Depends(get_db)
) -> list[Warehouse]:
    return service.create_warehouses(db, body)


@router.get("", operation_id="listWarehouses")
def list_warehouses(db: Session = Depends(get_db)) -> list[Warehouse]:
    return service.list_warehouses(db)


@router.put("", operation_id="updateWarehouses")
def update_warehouses(
    body: UpdateWarehousesRequest, db: Session = Depends(get_db)
) -> list[Warehouse]:
    return service.update_warehouses(db, body)


@router.delete("", operation_id="deleteWarehouses")
def delete_warehouses(
    body: WarehouseIdsRequest, db: Session = Depends(get_db)
) -> list[Warehouse]:
    return service.delete_warehouses(db, body)


@router.put("/{warehouseId}", operation_id="updateWarehouse")
def update_warehouse(
    warehouseId: str, body: UpdateWarehouseRequest, db: Session = Depends(get_db)
) -> Warehouse:
    return service.update_warehouse(db, warehouseId, body)


@router.delete("/{warehouseId}", operation_id="deleteWarehouse")
def delete_warehouse(warehouseId: str, db: Session = Depends(get_db)) -> Warehouse:
    return service.delete_warehouse(db, warehouseId)