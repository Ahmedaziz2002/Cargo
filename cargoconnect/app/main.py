from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings
from app.database.connection import engine
from app.database.models import Base
from app.routers import admin, auth, consignments, customers, messages, tracking

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title=settings.app_name,
    description="Direct, transparent logistics for customers and CargoConnect staff.",
)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret,
    session_cookie=settings.session_cookie_name,
    https_only=settings.environment == "production",
    same_site="lax",
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

app.include_router(auth.router)
app.include_router(consignments.router)
app.include_router(customers.router)
app.include_router(tracking.router)
app.include_router(admin.router)
app.include_router(messages.router)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/", response_class=HTMLResponse)
def landing_page(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"app_name": settings.app_name},
    )


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": settings.app_name}
