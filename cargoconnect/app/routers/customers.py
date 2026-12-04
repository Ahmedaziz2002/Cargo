from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.auth_service import get_current_user

router = APIRouter(tags=["customer pages"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "register.html")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "login.html")


@router.get("/dashboard", response_class=HTMLResponse)
def customer_dashboard(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user.role != "customer":
        return RedirectResponse("/admin", status_code=302)
    return templates.TemplateResponse(request, "customer_dashboard.html", {"user": user})


@router.get("/consignments/request", response_class=HTMLResponse)
def shipment_request_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    return templates.TemplateResponse(
        request,
        "request_shipment.html",
        {"user": user},
    )


@router.get("/support", response_class=HTMLResponse)
def customer_support_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user.role != "customer":
        return RedirectResponse("/admin", status_code=302)
    return templates.TemplateResponse(request, "support.html", {"user": user})


@router.get("/tracking", response_class=HTMLResponse)
def tracking_search_page(request: Request):
    return templates.TemplateResponse(request, "tracking.html")


@router.get("/tracking/{tracking_number}", response_class=HTMLResponse)
def tracking_result_page(tracking_number: str, request: Request):
    return templates.TemplateResponse(
        request,
        "tracking.html",
        {"initial_tracking_number": tracking_number.upper()},
    )
