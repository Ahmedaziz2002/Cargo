from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Consignment, TrackingEvent
from app.schemas.consignment import PublicTrackingResponse

router = APIRouter(prefix="/api/tracking", tags=["tracking"])


@router.get("/{tracking_number}", response_model=PublicTrackingResponse)
def public_tracking(tracking_number: str, db: Session = Depends(get_db)):
    consignment = db.scalar(
        select(Consignment).where(
            Consignment.tracking_number == tracking_number.strip().upper()
        )
    )
    if not consignment:
        raise HTTPException(status_code=404, detail="Tracking reference not found.")

    events = db.scalars(
        select(TrackingEvent)
        .where(TrackingEvent.consignment_id == consignment.id)
        .order_by(TrackingEvent.created_at.asc(), TrackingEvent.id.asc())
    ).all()
    return PublicTrackingResponse(
        tracking_number=consignment.tracking_number,
        origin=consignment.origin,
        destination=consignment.destination,
        status=consignment.status,
        updated_at=consignment.updated_at,
        events=events,
    )
