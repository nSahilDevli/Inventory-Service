"""SQLAlchemy ORM models for Neon persistence."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class WarehouseRow(Base):
    __tablename__ = "warehouses"

    warehouse_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(512), nullable=False)


class StockPositionRow(Base):
    __tablename__ = "stock_positions"

    product_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    warehouse_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("warehouses.warehouse_id"), primary_key=True
    )
    on_hand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ReservationRow(Base):
    __tablename__ = "reservations"

    reservation_id: Mapped[str] = mapped_column(
        String(128), primary_key=True, default=lambda: f"RSV-{uuid4().hex[:12]}"
    )
    order_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="RESERVED")
    idempotency_key: Mapped[str | None] = mapped_column(String(256), unique=True, nullable=True)
    request_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True)

    lines: Mapped[list["ReservationLineRow"]] = relationship(
        back_populates="reservation", cascade="all, delete-orphan"
    )


class ReservationLineRow(Base):
    __tablename__ = "reservation_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reservation_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("reservations.reservation_id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[str] = mapped_column(String(128), nullable=False)
    warehouse_id: Mapped[str] = mapped_column(String(128), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    reservation: Mapped["ReservationRow"] = relationship(back_populates="lines")


class InventoryEventRow(Base):
    __tablename__ = "inventory_events"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: uuid4().hex)
    topic: Mapped[str] = mapped_column(String(256), nullable=False, default="inventory.stock.events")
    message_key: Mapped[str] = mapped_column(String(256), nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    publish_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processing_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)