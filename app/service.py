"""Inventory domain logic backed by Neon Postgres."""

from __future__ import annotations

import hashlib
import json
import math
from uuid import uuid4

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.events import append_outbox_event
from app.kafka.config import load_kafka_settings
from app.kafka.events import (
    ReservationEventLine,
    StockAdjustedEvent,
    StockCreatedEvent,
    StockDeductedEvent,
    StockLowEvent,
    StockReleasedEvent,
    StockReservedEvent,
    StockUpdatedEvent,
)
from app.models import (
    ReservationLineRow,
    ReservationRow,
    StockPositionRow,
    WarehouseRow,
)
from app.schemas import (
    AvailabilityCheckRequest,
    AvailabilityLineResult,
    AvailabilityResult,
    BasketAvailabilityResult,
    CreateReservationRequest,
    CreateStockPositionsRequest,
    CreateWarehousesRequest,
    LineError,
    PaginatedStockPositions,
    Pagination,
    PositionRef,
    PositionRefsRequest,
    ReorderPointUpdate,
    Reservation,
    ReservationLine,
    ReservationStatus,
    StockAdjustmentsRequest,
    StockPosition,
    StockStatus,
    UpdateReorderPointsRequest,
    UpdateWarehouseRequest,
    UpdateWarehousesRequest,
    Warehouse,
    WarehouseAvailability,
    WarehouseIdsRequest,
)
from app.stock import (
    available_quantity,
    is_low_transition,
    position_to_schema,
    stock_status,
)


KAFKA_SETTINGS = load_kafka_settings()


def _warehouse_schema(row: WarehouseRow) -> Warehouse:
    return Warehouse(warehouseId=row.warehouse_id, name=row.name)


def _reservation_schema(row: ReservationRow) -> Reservation:
    return Reservation(
        reservationId=row.reservation_id,
        orderId=row.order_id,
        status=ReservationStatus(row.status),
        lines=[
            ReservationLine(
                productId=line.product_id,
                warehouseId=line.warehouse_id,
                quantity=line.quantity,
            )
            for line in row.lines
        ],
    )


def _get_position(session: Session, product_id: str, warehouse_id: str) -> StockPositionRow | None:
    return session.get(StockPositionRow, (product_id, warehouse_id))


def _fingerprint(order_id: str, lines: list[ReservationLine]) -> str:
    payload = {
        "orderId": order_id,
        "lines": [
            {"productId": l.product_id, "warehouseId": l.warehouse_id, "quantity": l.quantity}
            for l in sorted(lines, key=lambda x: (x.product_id, x.warehouse_id))
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _line_snapshot(row: StockPositionRow, quantity: int) -> dict:
    return {
        "productId": row.product_id,
        "warehouseId": row.warehouse_id,
        "quantity": quantity,
        "onHand": row.on_hand,
        "reserved": row.reserved,
        "available": available_quantity(row.on_hand, row.reserved),
    }


def create_warehouses(session: Session, body: CreateWarehousesRequest) -> list[Warehouse]:
    errors: list[LineError] = []
    for wh in body.warehouses:
        if session.get(WarehouseRow, wh.warehouse_id):
            errors.append(
                LineError(warehouseId=wh.warehouse_id, detail="Warehouse already exists")
            )
    if errors:
        raise DomainError(
            status=409,
            type_suffix="warehouse-exists",
            title="Warehouse conflict",
            detail="One or more warehouses already exist",
            errors=errors,
        )
    created: list[Warehouse] = []
    for wh in body.warehouses:
        row = WarehouseRow(warehouse_id=wh.warehouse_id, name=wh.name)
        session.add(row)
        created.append(_warehouse_schema(row))
    session.flush()
    return created


def list_warehouses(session: Session) -> list[Warehouse]:
    rows = session.scalars(select(WarehouseRow).order_by(WarehouseRow.warehouse_id)).all()
    return [_warehouse_schema(r) for r in rows]


def update_warehouse(session: Session, warehouse_id: str, body: UpdateWarehouseRequest) -> Warehouse:
    row = session.get(WarehouseRow, warehouse_id)
    if row is None:
        raise DomainError(
            status=404,
            type_suffix="not-found",
            title="Not found",
            detail=f"Warehouse '{warehouse_id}' does not exist",
        )
    row.name = body.name
    session.flush()
    return _warehouse_schema(row)


def update_warehouses(session: Session, body: UpdateWarehousesRequest) -> list[Warehouse]:
    errors: list[LineError] = []
    for wh in body.warehouses:
        if session.get(WarehouseRow, wh.warehouse_id) is None:
            errors.append(
                LineError(warehouseId=wh.warehouse_id, detail="Warehouse does not exist")
            )
    if errors:
        raise DomainError(
            status=404,
            type_suffix="not-found",
            title="Not found",
            detail="One or more warehouses do not exist",
            errors=errors,
        )
    out: list[Warehouse] = []
    for wh in body.warehouses:
        row = session.get(WarehouseRow, wh.warehouse_id)
        assert row is not None
        row.name = wh.name
        out.append(_warehouse_schema(row))
    session.flush()
    return out


def delete_warehouse(session: Session, warehouse_id: str) -> Warehouse:
    row = session.get(WarehouseRow, warehouse_id)
    if row is None:
        raise DomainError(
            status=404,
            type_suffix="not-found",
            title="Not found",
            detail=f"Warehouse '{warehouse_id}' does not exist",
        )
    count = session.scalar(
        select(func.count())
        .select_from(StockPositionRow)
        .where(StockPositionRow.warehouse_id == warehouse_id)
    )
    if count and count > 0:
        raise DomainError(
            status=409,
            type_suffix="warehouse-in-use",
            title="Warehouse in use",
            detail="Warehouse still has stock positions",
            errors=[LineError(warehouseId=warehouse_id, detail="Has stock positions")],
        )
    wh = _warehouse_schema(row)
    session.delete(row)
    session.flush()
    return wh


def delete_warehouses(session: Session, body: WarehouseIdsRequest) -> list[Warehouse]:
    errors: list[LineError] = []
    for wid in body.warehouse_ids:
        if session.get(WarehouseRow, wid) is None:
            errors.append(LineError(warehouseId=wid, detail="Warehouse does not exist"))
        else:
            count = session.scalar(
                select(func.count())
                .select_from(StockPositionRow)
                .where(StockPositionRow.warehouse_id == wid)
            )
            if count and count > 0:
                errors.append(LineError(warehouseId=wid, detail="Has stock positions"))
    if errors:
        status = 404 if any("does not exist" in e.detail for e in errors) else 409
        raise DomainError(
            status=status,
            type_suffix="warehouse-delete-conflict",
            title="Cannot delete warehouse",
            detail="One or more warehouses cannot be deleted",
            errors=errors,
        )
    deleted: list[Warehouse] = []
    for wid in body.warehouse_ids:
        row = session.get(WarehouseRow, wid)
        assert row is not None
        deleted.append(_warehouse_schema(row))
        session.delete(row)
    session.flush()
    return deleted


def create_stock_positions(session: Session, body: CreateStockPositionsRequest) -> list[StockPosition]:
    errors: list[LineError] = []
    for pos in body.positions:
        if session.get(WarehouseRow, pos.warehouse_id) is None:
            errors.append(
                LineError(
                    productId=pos.product_id,
                    warehouseId=pos.warehouse_id,
                    detail="Warehouse does not exist",
                )
            )
        elif _get_position(session, pos.product_id, pos.warehouse_id):
            errors.append(
                LineError(
                    productId=pos.product_id,
                    warehouseId=pos.warehouse_id,
                    detail="Stock position already exists",
                )
            )
    if errors:
        status = 404 if any("Warehouse" in e.detail for e in errors) else 409
        raise DomainError(
            status=status,
            type_suffix="stock-position-conflict",
            title="Cannot create stock position",
            detail="One or more stock positions cannot be created",
            errors=errors,
        )
    created: list[StockPosition] = []
    for pos in body.positions:
        row = StockPositionRow(
            product_id=pos.product_id,
            warehouse_id=pos.warehouse_id,
            on_hand=pos.on_hand,
            reserved=0,
            reorder_point=pos.reorder_point,
        )
        session.add(row)
        session.flush()
        schema = position_to_schema(row)
        created.append(schema)
        append_outbox_event(
            session,
            topic=KAFKA_SETTINGS.stock_topic,
            message_key=pos.product_id,
            event=StockCreatedEvent(
                productId=pos.product_id,
                warehouseId=pos.warehouse_id,
                onHand=row.on_hand,
                reserved=row.reserved,
                available=schema.available,
                reorderPoint=row.reorder_point,
                stockStatus=schema.stock_status.value,
            ),
        )
    return created


def list_stock_positions(
    session: Session,
    *,
    product_id: str | None,
    warehouse_id: str | None,
    stock_status_filter: StockStatus | None,
    page: int,
    limit: int,
) -> PaginatedStockPositions:
    stmt: Select[tuple[StockPositionRow]] = select(StockPositionRow)
    if product_id:
        stmt = stmt.where(StockPositionRow.product_id == product_id)
    if warehouse_id:
        stmt = stmt.where(StockPositionRow.warehouse_id == warehouse_id)
    rows = session.scalars(stmt).all()
    schemas = [position_to_schema(r) for r in rows]
    if stock_status_filter:
        schemas = [s for s in schemas if s.stock_status == stock_status_filter]
    total = len(schemas)
    total_pages = max(1, math.ceil(total / limit)) if total else 0
    start = (page - 1) * limit
    page_items = schemas[start : start + limit]
    return PaginatedStockPositions(
        positions=page_items,
        pagination=Pagination(
            currentPage=page,
            pageSize=limit,
            totalRecords=total,
            totalPages=total_pages if total else 0,
        ),
    )


def update_reorder_points(session: Session, body: UpdateReorderPointsRequest) -> list[StockPosition]:
    errors: list[LineError] = []
    for pos in body.positions:
        if _get_position(session, pos.product_id, pos.warehouse_id) is None:
            errors.append(
                LineError(
                    productId=pos.product_id,
                    warehouseId=pos.warehouse_id,
                    detail="Stock position does not exist",
                )
            )
    if errors:
        raise DomainError(
            status=404,
            type_suffix="not-found",
            title="Not found",
            detail="One or more stock positions do not exist",
            errors=errors,
        )
    updated: list[StockPosition] = []
    for pos in body.positions:
        row = _get_position(session, pos.product_id, pos.warehouse_id)
        assert row is not None
        before = stock_status(row.on_hand, row.reserved, row.reorder_point)
        row.reorder_point = pos.reorder_point
        after = stock_status(row.on_hand, row.reserved, row.reorder_point)
        schema = position_to_schema(row)
        updated.append(schema)
        append_outbox_event(
            session,
            topic=KAFKA_SETTINGS.stock_topic,
            message_key=pos.product_id,
            event=StockUpdatedEvent(
                productId=pos.product_id,
                warehouseId=pos.warehouse_id,
                onHand=row.on_hand,
                reserved=row.reserved,
                available=schema.available,
                reorderPoint=row.reorder_point,
                stockStatus=after.value,
            ),
        )
        if is_low_transition(before, after):
            append_outbox_event(
                session,
                topic=KAFKA_SETTINGS.low_stock_topic,
                message_key=pos.product_id,
                event=StockLowEvent(
                    productId=pos.product_id,
                    warehouseId=pos.warehouse_id,
                    available=schema.available,
                    reorderPoint=row.reorder_point,
                    stockStatus=after.value,
                ),
            )
    session.flush()
    return updated


def delete_stock_positions(session: Session, body: PositionRefsRequest) -> list[StockPosition]:
    errors: list[LineError] = []
    snapshots: list[StockPosition] = []
    for ref in body.positions:
        row = _get_position(session, ref.product_id, ref.warehouse_id)
        if row is None:
            errors.append(
                LineError(
                    productId=ref.product_id,
                    warehouseId=ref.warehouse_id,
                    detail="Stock position does not exist",
                )
            )
        elif row.on_hand != 0 or row.reserved != 0:
            errors.append(
                LineError(
                    productId=ref.product_id,
                    warehouseId=ref.warehouse_id,
                    detail="Position must have onHand and reserved at 0",
                )
            )
        else:
            snapshots.append(position_to_schema(row))
    if errors:
        status = 404 if any("does not exist" in e.detail for e in errors) else 409
        raise DomainError(
            status=status,
            type_suffix="stock-position-delete-conflict",
            title="Cannot delete stock position",
            detail="One or more stock positions cannot be deleted",
            errors=errors,
        )
    for ref in body.positions:
        row = _get_position(session, ref.product_id, ref.warehouse_id)
        assert row is not None
        session.delete(row)
    session.flush()
    return snapshots


def check_availability(
    session: Session,
    *,
    product_id: str,
    quantity: int,
    warehouse_id: str | None,
) -> AvailabilityResult:
    stmt = select(StockPositionRow).where(StockPositionRow.product_id == product_id)
    if warehouse_id:
        stmt = stmt.where(StockPositionRow.warehouse_id == warehouse_id)
    rows = list(session.scalars(stmt).all())
    if not rows:
        raise DomainError(
            status=404,
            type_suffix="not-found",
            title="Not found",
            detail=f"No stock position for product '{product_id}'",
        )
    warehouses = [
        WarehouseAvailability(warehouseId=r.warehouse_id, available=available_quantity(r.on_hand, r.reserved))
        for r in rows
    ]
    total_avail = sum(w.available for w in warehouses)
    fulfillable = total_avail >= quantity
    return AvailabilityResult(
        productId=product_id,
        quantity=quantity,
        warehouseId=warehouse_id,
        fulfillable=fulfillable,
        availableQuantity=total_avail if warehouse_id is None else warehouses[0].available,
        warehouses=warehouses,
    )


def check_basket_availability(session: Session, body: AvailabilityCheckRequest) -> BasketAvailabilityResult:
    lines: list[AvailabilityLineResult] = []
    for line in body.lines:
        stmt = select(StockPositionRow).where(StockPositionRow.product_id == line.product_id)
        if line.warehouse_id:
            stmt = stmt.where(StockPositionRow.warehouse_id == line.warehouse_id)
        rows = list(session.scalars(stmt).all())
        if not rows:
            avail = 0
            fulfillable = False
        else:
            avail = sum(available_quantity(r.on_hand, r.reserved) for r in rows)
            fulfillable = avail >= line.quantity
        lines.append(
            AvailabilityLineResult(
                productId=line.product_id,
                warehouseId=line.warehouse_id,
                quantity=line.quantity,
                fulfillable=fulfillable,
                availableQuantity=avail,
            )
        )
    return BasketAvailabilityResult(fulfillable=all(l.fulfillable for l in lines), lines=lines)


def adjust_stock(session: Session, body: StockAdjustmentsRequest) -> list[StockPosition]:
    errors: list[LineError] = []
    for adj in body.adjustments:
        row = _get_position(session, adj.product_id, adj.warehouse_id)
        if row is None:
            errors.append(
                LineError(
                    productId=adj.product_id,
                    warehouseId=adj.warehouse_id,
                    detail="Stock position does not exist",
                )
            )
        elif row.on_hand + adj.delta < row.reserved:
            errors.append(
                LineError(
                    productId=adj.product_id,
                    warehouseId=adj.warehouse_id,
                    detail=f"onHand + delta would be below reserved ({row.reserved})",
                )
            )
    if errors:
        raise DomainError(
            status=409 if any("below reserved" in e.detail for e in errors) else 404,
            type_suffix="adjustment-conflict",
            title="Cannot adjust stock",
            detail="One or more adjustments cannot be applied",
            errors=errors,
        )
    updated: list[StockPosition] = []
    for adj in body.adjustments:
        row = _get_position(session, adj.product_id, adj.warehouse_id)
        assert row is not None
        before = stock_status(row.on_hand, row.reserved, row.reorder_point)
        row.on_hand += adj.delta
        after = stock_status(row.on_hand, row.reserved, row.reorder_point)
        schema = position_to_schema(row)
        updated.append(schema)
        append_outbox_event(
            session,
            topic=KAFKA_SETTINGS.stock_topic,
            message_key=adj.product_id,
            event=StockAdjustedEvent(
                productId=adj.product_id,
                warehouseId=adj.warehouse_id,
                delta=adj.delta,
                reason=adj.reason.value,
                onHand=row.on_hand,
                reserved=row.reserved,
                available=schema.available,
                stockStatus=after.value,
            ),
        )
        append_outbox_event(
            session,
            topic=KAFKA_SETTINGS.stock_topic,
            message_key=adj.product_id,
            event=StockUpdatedEvent(
                productId=adj.product_id,
                warehouseId=adj.warehouse_id,
                onHand=row.on_hand,
                reserved=row.reserved,
                available=schema.available,
                reorderPoint=row.reorder_point,
                stockStatus=after.value,
            ),
        )
        if is_low_transition(before, after):
            append_outbox_event(
                session,
                topic=KAFKA_SETTINGS.low_stock_topic,
                message_key=adj.product_id,
                event=StockLowEvent(
                    productId=adj.product_id,
                    warehouseId=adj.warehouse_id,
                    available=schema.available,
                    reorderPoint=row.reorder_point,
                    stockStatus=after.value,
                ),
            )
    session.flush()
    return updated


def create_reservation(
    session: Session, body: CreateReservationRequest, idempotency_key: str
) -> tuple[Reservation, bool]:
    lines = [
        ReservationLine(
            productId=line.product_id,
            warehouseId=line.warehouse_id,
            quantity=line.quantity,
        )
        for line in body.lines
    ]
    fingerprint = _fingerprint(body.order_id, lines)
    existing = session.scalar(
        select(ReservationRow).where(ReservationRow.idempotency_key == idempotency_key)
    )
    if existing:
        if existing.request_fingerprint != fingerprint:
            raise DomainError(
                status=409,
                type_suffix="idempotency-mismatch",
                title="Idempotency conflict",
                detail="Idempotency-Key was reused with a different request body",
            )
        return _reservation_schema(existing), True

    errors: list[LineError] = []
    for line in lines:
        row = _get_position(session, line.product_id, line.warehouse_id)
        if row is None:
            errors.append(
                LineError(
                    productId=line.product_id,
                    warehouseId=line.warehouse_id,
                    detail="Stock position does not exist",
                )
            )
        elif available_quantity(row.on_hand, row.reserved) < line.quantity:
            avail = available_quantity(row.on_hand, row.reserved)
            errors.append(
                LineError(
                    productId=line.product_id,
                    warehouseId=line.warehouse_id,
                    detail=f"Available is {avail}, requested {line.quantity}",
                )
            )
    if errors:
        raise DomainError(
            status=409,
            type_suffix="insufficient-stock",
            title="Insufficient stock",
            detail="One or more lines cannot be reserved",
            errors=errors,
        )

    reservation = ReservationRow(
        reservation_id=f"RSV-{uuid4().hex[:12]}",
        order_id=body.order_id,
        status=ReservationStatus.RESERVED.value,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
    )
    session.add(reservation)
    session.flush()
    event_lines: list[ReservationEventLine] = []
    for line in lines:
        session.add(
            ReservationLineRow(
                reservation_id=reservation.reservation_id,
                product_id=line.product_id,
                warehouse_id=line.warehouse_id,
                quantity=line.quantity,
            )
        )
        row = _get_position(session, line.product_id, line.warehouse_id)
        assert row is not None
        row.reserved += line.quantity
        session.flush()
        event_lines.append(ReservationEventLine(**_line_snapshot(row, line.quantity)))

    append_outbox_event(
        session,
        topic=KAFKA_SETTINGS.stock_topic,
        message_key=body.order_id,
        event=StockReservedEvent(
            reservationId=reservation.reservation_id,
            orderId=body.order_id,
            lines=event_lines,
        ),
    )
    session.refresh(reservation)
    return _reservation_schema(reservation), False


def _release_one(session: Session, reservation_id: str) -> Reservation:
    row = session.get(ReservationRow, reservation_id)
    if row is None:
        raise DomainError(
            status=404,
            type_suffix="not-found",
            title="Not found",
            detail=f"Reservation '{reservation_id}' does not exist",
            errors=[LineError(reservationId=reservation_id, detail="Reservation does not exist")],
        )
    if row.status != ReservationStatus.RESERVED.value:
        raise DomainError(
            status=409,
            type_suffix="reservation-state",
            title="Reservation conflict",
            detail=f"Reservation is {row.status}, not RESERVED",
            errors=[LineError(reservationId=reservation_id, detail=f"Status is {row.status}")],
        )
    event_lines: list[ReservationEventLine] = []
    for line in row.lines:
        pos = _get_position(session, line.product_id, line.warehouse_id)
        assert pos is not None
        pos.reserved -= line.quantity
        session.flush()
        event_lines.append(ReservationEventLine(**_line_snapshot(pos, line.quantity)))
    row.status = ReservationStatus.RELEASED.value
    append_outbox_event(
        session,
        topic=KAFKA_SETTINGS.stock_topic,
        message_key=row.order_id,
        event=StockReleasedEvent(
            reservationId=row.reservation_id,
            orderId=row.order_id,
            lines=event_lines,
        ),
    )
    session.flush()
    return _reservation_schema(row)


def release_reservation(session: Session, reservation_id: str) -> Reservation:
    return _release_one(session, reservation_id)


def release_reservations(session: Session, reservation_ids: list[str]) -> list[Reservation]:
    errors: list[LineError] = []
    for rid in reservation_ids:
        row = session.get(ReservationRow, rid)
        if row is None:
            errors.append(LineError(reservationId=rid, detail="Reservation does not exist"))
        elif row.status != ReservationStatus.RESERVED.value:
            errors.append(LineError(reservationId=rid, detail=f"Status is {row.status}"))
    if errors:
        raise DomainError(
            status=404 if any("does not exist" in e.detail for e in errors) else 409,
            type_suffix="release-conflict",
            title="Cannot release reservation",
            detail="One or more reservations cannot be released",
            errors=errors,
        )
    return [_release_one(session, rid) for rid in reservation_ids]


def _commit_one(session: Session, reservation_id: str) -> Reservation:
    row = session.get(ReservationRow, reservation_id)
    if row is None:
        raise DomainError(
            status=404,
            type_suffix="not-found",
            title="Not found",
            detail=f"Reservation '{reservation_id}' does not exist",
            errors=[LineError(reservationId=reservation_id, detail="Reservation does not exist")],
        )
    if row.status != ReservationStatus.RESERVED.value:
        raise DomainError(
            status=409,
            type_suffix="reservation-state",
            title="Reservation conflict",
            detail=f"Reservation is {row.status}, not RESERVED",
            errors=[LineError(reservationId=reservation_id, detail=f"Status is {row.status}")],
        )
    event_lines: list[ReservationEventLine] = []
    for line in row.lines:
        pos = _get_position(session, line.product_id, line.warehouse_id)
        assert pos is not None
        before = stock_status(pos.on_hand, pos.reserved, pos.reorder_point)
        pos.on_hand -= line.quantity
        pos.reserved -= line.quantity
        after = stock_status(pos.on_hand, pos.reserved, pos.reorder_point)
        session.flush()
        event_lines.append(ReservationEventLine(**_line_snapshot(pos, line.quantity)))
        if is_low_transition(before, after):
            schema = position_to_schema(pos)
            append_outbox_event(
                session,
                topic=KAFKA_SETTINGS.low_stock_topic,
                message_key=line.product_id,
                event=StockLowEvent(
                    productId=line.product_id,
                    warehouseId=line.warehouse_id,
                    available=schema.available,
                    reorderPoint=pos.reorder_point,
                    stockStatus=after.value,
                ),
            )
    row.status = ReservationStatus.COMMITTED.value
    append_outbox_event(
        session,
        topic=KAFKA_SETTINGS.stock_topic,
        message_key=row.order_id,
        event=StockDeductedEvent(
            reservationId=row.reservation_id,
            orderId=row.order_id,
            lines=event_lines,
        ),
    )
    session.flush()
    return _reservation_schema(row)


def commit_reservation(session: Session, reservation_id: str) -> Reservation:
    return _commit_one(session, reservation_id)


def commit_reservations(session: Session, reservation_ids: list[str]) -> list[Reservation]:
    errors: list[LineError] = []
    for rid in reservation_ids:
        row = session.get(ReservationRow, rid)
        if row is None:
            errors.append(LineError(reservationId=rid, detail="Reservation does not exist"))
        elif row.status != ReservationStatus.RESERVED.value:
            errors.append(LineError(reservationId=rid, detail=f"Status is {row.status}"))
    if errors:
        raise DomainError(
            status=404 if any("does not exist" in e.detail for e in errors) else 409,
            type_suffix="commit-conflict",
            title="Cannot commit reservation",
            detail="One or more reservations cannot be committed",
            errors=errors,
        )
    return [_commit_one(session, rid) for rid in reservation_ids]