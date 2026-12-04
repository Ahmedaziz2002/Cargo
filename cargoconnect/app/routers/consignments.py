from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Consignment, TrackingEvent
from app.schemas.consignment import (
    ConsignmentCreate,
    ConsignmentResponse,
    TrackingEventResponse,
)
from app.services.auth_service import get_current_user
from app.services.tracking_service import generate_tracking_number

router = APIRouter(prefix="/api/consignments", tags=["consignments"])


def get_owned_consignment(
    consignment_id: int, request: Request, db: Session
) -> Consignment:
    user = get_current_user(request, db)
    consignment = db.get(Consignment, consignment_id)
    if not consignment:
        raise HTTPException(status_code=404, detail="Consignment not found.")
    if consignment.customer_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="You cannot access this consignment.")
    return consignment


@router.post("", response_model=ConsignmentResponse, status_code=status.HTTP_201_CREATED)
def create_consignment(
    payload: ConsignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    consignment = Consignment(
        tracking_number=generate_tracking_number(db),
        customer_id=user.id,
        origin=payload.origin,
        destination=payload.destination,
        goods_description=payload.goods_description,
        weight=payload.weight,
        status="REQUESTED",
    )
    db.add(consignment)
    db.flush()
    db.add(
        TrackingEvent(
            consignment_id=consignment.id,
            status="REQUESTED",
            location=payload.origin,
            description="Shipment request submitted for review.",
            created_by=None,
        )
    )
    db.commit()
    db.refresh(consignment)
    return consignment


@router.get("/my", response_model=list[ConsignmentResponse])
def my_consignments(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    consignments = db.scalars(
        select(Consignment)
        .where(Consignment.customer_id == user.id)
        .order_by(Consignment.created_at.desc())
    ).all()
    return consignments


@router.get("/{consignment_id}", response_model=ConsignmentResponse)
def get_consignment(
    consignment_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    return get_owned_consignment(consignment_id, request, db)


@router.get(
    "/{consignment_id}/events",
    response_model=list[TrackingEventResponse],
)
def consignment_events(
    consignment_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    consignment = get_owned_consignment(consignment_id, request, db)
    return db.scalars(
        select(TrackingEvent)
        .where(TrackingEvent.consignment_id == consignment.id)
        .order_by(TrackingEvent.created_at.asc(), TrackingEvent.id.asc())
    ).all()
