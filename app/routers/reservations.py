from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app import service
from app.schemas import CreateReservationRequest, Reservation, ReservationIdsRequest

router = APIRouter(prefix="/reservations", tags=["Reservations"])


@router.post("", operation_id="createReservation")
def create_reservation(
    body: CreateReservationRequest,
    response: Response,
    db: Session = Depends(get_db),
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=1)] = ...,
) -> Reservation:
    reservation, replay = service.create_reservation(db, body, idempotency_key)
    if replay:
        response.status_code = 200
    else:
        response.status_code = 201
    return reservation


@router.delete("", operation_id="releaseReservations")
def release_reservations(
    body: ReservationIdsRequest, db: Session = Depends(get_db)
) -> list[Reservation]:
    return service.release_reservations(db, body.reservation_ids)


@router.post("/commit", operation_id="commitReservations")
def commit_reservations(
    body: ReservationIdsRequest, db: Session = Depends(get_db)
) -> list[Reservation]:
    return service.commit_reservations(db, body.reservation_ids)


@router.delete("/{reservationId}", operation_id="releaseReservation")
def release_reservation(reservationId: str, db: Session = Depends(get_db)) -> Reservation:
    return service.release_reservation(db, reservationId)


@router.post("/{reservationId}/commit", operation_id="commitReservation")
def commit_reservation(reservationId: str, db: Session = Depends(get_db)) -> Reservation:
    return service.commit_reservation(db, reservationId)