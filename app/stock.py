"""Stock quantity and status helpers."""

from app.models import StockPositionRow
from app.schemas import StockPosition, StockStatus


def available_quantity(on_hand: int, reserved: int) -> int:
    return max(0, on_hand - reserved)


def stock_status(on_hand: int, reserved: int, reorder_point: int) -> StockStatus:
    avail = available_quantity(on_hand, reserved)
    if avail == 0:
        return StockStatus.OUT_OF_STOCK
    if avail <= reorder_point:
        return StockStatus.LOW_STOCK
    return StockStatus.NORMAL


def position_to_schema(row: StockPositionRow) -> StockPosition:
    avail = available_quantity(row.on_hand, row.reserved)
    return StockPosition(
        productId=row.product_id,
        warehouseId=row.warehouse_id,
        onHand=row.on_hand,
        reserved=row.reserved,
        available=avail,
        reorderPoint=row.reorder_point,
        stockStatus=stock_status(row.on_hand, row.reserved, row.reorder_point),
    )


def is_low_transition(before: StockStatus, after: StockStatus) -> bool:
    low_states = {StockStatus.LOW_STOCK, StockStatus.OUT_OF_STOCK}
    return before not in low_states and after in low_states