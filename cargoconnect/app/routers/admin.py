from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.database.connection import get_db
from app.database.models import Consignment, Notification, TrackingEvent
from app.schemas.admin import (
    AdminConsignmentResponse,
    AdminDashboardResponse,
    TrackingEventCreate,
)
from app.services.auth_service import get_admin_user, get_current_user

router = APIRouter(tags=["admin"])
api = APIRouter(prefix="/api/admin", tags=["admin"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")


@router.get("/admin", response_class=HTMLResponse)
def admin_dashboard_page(request: Request, db: Session = Depends(get_db)):
    admin = get_admin_user(request, db)
    return templates.TemplateResponse(request, "admin_dashboard.html", {"user": admin})


@api.get("/dashboard", response_model=AdminDashboardResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    get_admin_user(request, db)
    total = db.scalar(select(func.count()).select_from(Consignment)) or 0
    pending = db.scalar(
        select(func.count()).select_from(Consignment).where(Consignment.status == "REQUESTED")
    ) or 0
    in_transit = db.scalar(
        select(func.count()).select_from(Consignment).where(Consignment.status == "IN_TRANSIT")
    ) or 0
    delivered = db.scalar(
        select(func.count()).select_from(Consignment).where(Consignment.status == "DELIVERED")
    ) or 0
    delayed = db.scalar(
        select(func.count()).select_from(Consignment).where(Consignment.status == "DELAYED")
    ) or 0
    activity = db.scalars(
        select(TrackingEvent).order_by(
            TrackingEvent.created_at.desc(), TrackingEvent.id.desc()
        ).limit(10)
    ).all()
    return AdminDashboardResponse(
        total_consignments=total,
        pending_requests=pending,
        in_transit=in_transit,
        delivered=delivered,
        delayed=delayed,
        recent_activity=activity,
    )


@api.get("/consignments", response_model=list[AdminConsignmentResponse])
def admin_consignments(request: Request, db: Session = Depends(get_db)):
    get_admin_user(request, db)
    consignments = db.scalars(
        select(Consignment)
        .options(joinedload(Consignment.customer), joinedload(Consignment.events))
        .order_by(Consignment.created_at.desc())
    ).unique().all()
    return [
        AdminConsignmentResponse(
            id=item.id,
            tracking_number=item.tracking_number,
            customer_name=item.customer.full_name,
            customer_email=item.customer.email,
            origin=item.origin,
            destination=item.destination,
            goods_description=item.goods_description,
            weight=item.weight,
            status=item.status,
            created_at=item.created_at,
            updated_at=item.updated_at,
            events=item.events,
        )
        for item in consignments
    ]


@api.post(
    "/consignments/{consignment_id}/events",
    response_model=AdminConsignmentResponse,
)
def add_tracking_event(
    consignment_id: int,
    payload: TrackingEventCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    admin = get_admin_user(request, db)
    consignment = db.scalar(
        select(Consignment)
        .options(joinedload(Consignment.customer))
        .where(Consignment.id == consignment_id)
    )
    if not consignment:
        raise HTTPException(status_code=404, detail="Consignment not found.")

    event = TrackingEvent(
        consignment_id=consignment.id,
        status=payload.status,
        location=payload.location,
        description=payload.description,
        created_by=admin.id,
    )
    consignment.status = payload.status
    db.add(event)
    db.add(
        Notification(
            user_id=consignment.customer_id,
            consignment_id=consignment.id,
            title=f"Shipment update: {payload.status.replace('_', ' ').title()}",
            message=f"{consignment.tracking_number}: {payload.description} (Location: {payload.location})",
        )
    )
    db.commit()
    db.refresh(consignment)
    return AdminConsignmentResponse(
        id=consignment.id,
        tracking_number=consignment.tracking_number,
        customer_name=consignment.customer.full_name,
        customer_email=consignment.customer.email,
        origin=consignment.origin,
        destination=consignment.destination,
        goods_description=consignment.goods_description,
        weight=consignment.weight,
        status=consignment.status,
        created_at=consignment.created_at,
        updated_at=consignment.updated_at,
        events=consignment.events,
    )


@router.get("/api/notifications")
def customer_notifications(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    notifications = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    ).all()
    return [
        {
            "id": item.id,
            "consignment_id": item.consignment_id,
            "title": item.title,
            "message": item.message,
            "is_read": item.is_read,
            "created_at": item.created_at,
        }
        for item in notifications
    ]


@router.patch("/api/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    notification = db.get(Notification, notification_id)
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if notification.user_id != user.id:
        raise HTTPException(status_code=403, detail="You cannot access this notification.")
    notification.is_read = True
    db.commit()
    return {"id": notification.id, "is_read": notification.is_read}


router.include_router(api)
