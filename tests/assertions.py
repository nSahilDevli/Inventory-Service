"""Reusable HTTP response and event assertions."""

from typing import Any, Type, TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel, TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InventoryEventRow
from app.schemas import Problem

T = TypeVar("T", bound=BaseModel)


def assert_json_response(
    response,
    expected_status: int,
    model: Type[T] | None = None,
) -> Any:
    assert response.status_code == expected_status, response.text
    assert "application/json" in response.headers.get("content-type", "")
    data = response.json()
    if model is None:
        return data
    if isinstance(model, type) and issubclass(model, BaseModel):
        return model.model_validate(data)
    return TypeAdapter(model).validate_python(data)


def assert_problem(response, expected_status: int) -> Problem:
    return assert_json_response(response, expected_status, Problem)


def count_events(session: Session, event_type: str) -> int:
    from sqlalchemy import func

    return (
        session.scalar(
            select(func.count())
            .select_from(InventoryEventRow)
            .where(InventoryEventRow.event_type == event_type)
        )
        or 0
    )


def events_for(session: Session, event_type: str) -> list[InventoryEventRow]:
    return list(
        session.scalars(
            select(InventoryEventRow)
            .where(InventoryEventRow.event_type == event_type)
            .order_by(InventoryEventRow.occurred_at)
        ).all()
    )