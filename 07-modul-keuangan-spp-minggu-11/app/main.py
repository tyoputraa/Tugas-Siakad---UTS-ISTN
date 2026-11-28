from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.exceptions import AppError
from app.models import entities  # noqa: F401
from app.routers import api, auth
from app.seed import seed_demo_data
from app.services.auth_service import AuthService
from app.services.scheduler_service import scheduler_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

APP_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()

    scheduler_service.start()
    try:
        yield
    finally:
        scheduler_service.shutdown()


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description=(
        "Sistem Manajemen Pembayaran SPP Mahasiswa (PBO Minggu 11: Modul Keuangan) "
        "dengan Billing Generator, Payment Processing Atomic, Late Penalty, KRS Blocking, "
        "APScheduler Reminder, Payment Gateway Webhook Simulation, Dashboard Keuangan, "
        "dan AI Financial Report."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(auth.router)
app.include_router(api.router)


@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "ok": False,
            "error_code": exc.error_code,
            "message": exc.message,
            "details": exc.details,
        },
    )


def _get_session_user(request: Request) -> dict | None:
    token = request.cookies.get(AuthService.SESSION_COOKIE_NAME)
    if not token:
        return None
    db = SessionLocal()
    try:
        return AuthService(db).get_user_from_token(token)
    finally:
        db.close()


def _render_app_page(
    request: Request,
    *,
    active_page: str,
    page_title: str,
    extra_context: dict | None = None,
    admin_only: bool = False,
):
    user = _get_session_user(request)
    if user is None:
        return RedirectResponse(url="/login", status_code=302)
    if admin_only and user.get("role") != "admin":
        return RedirectResponse(url="/student-portal", status_code=302)

    ctx = {
        "request": request,
        "user": user,
        "active_page": active_page,
        "page_title": page_title,
        "app_name": settings.app_name,
    }
    if extra_context:
        ctx.update(extra_context)
    return templates.TemplateResponse(request, "app.html", ctx)


@app.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "scheduler_jobs": len(scheduler_service.list_jobs()),
    }


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    user = _get_session_user(request)
    if user is not None:
        target = "/" if user.get("role") == "admin" else "/student-portal"
        return RedirectResponse(url=target, status_code=302)
    return templates.TemplateResponse(
        request,
        "login.html",
        {"request": request, "app_name": settings.app_name},
    )


@app.get("/", response_class=HTMLResponse)
def dashboard_page(request: Request):
    return _render_app_page(
        request,
        active_page="dashboard",
        page_title="Dashboard Keuangan",
        admin_only=True,
    )


@app.get("/billings", response_class=HTMLResponse)
def billings_page(request: Request):
    return _render_app_page(
        request,
        active_page="billings",
        page_title="Daftar Tagihan SPP",
    )


@app.get("/billings/{billing_id}", response_class=HTMLResponse)
def billing_detail_page(request: Request, billing_id: int):
    return _render_app_page(
        request,
        active_page="billing-detail",
        page_title=f"Detail Tagihan #{billing_id}",
        extra_context={"billing_id": billing_id},
    )


@app.get("/payments", response_class=HTMLResponse)
def payments_page(request: Request):
    return _render_app_page(
        request,
        active_page="payments",
        page_title="Riwayat Pembayaran",
    )


@app.get("/simulator", response_class=HTMLResponse)
def simulator_page(request: Request):
    return _render_app_page(
        request,
        active_page="simulator",
        page_title="Simulasi Payment Gateway & Webhook",
    )


@app.get("/student-portal", response_class=HTMLResponse)
def student_portal_page(request: Request):
    return _render_app_page(
        request,
        active_page="student-portal",
        page_title="Dashboard Mahasiswa",
    )


@app.get("/reminders", response_class=HTMLResponse)
def reminders_page(request: Request):
    return _render_app_page(
        request,
        active_page="reminders",
        page_title="Reminder Pembayaran & APScheduler",
        admin_only=True,
    )


@app.get("/ai-report", response_class=HTMLResponse)
def ai_report_page(request: Request):
    return _render_app_page(
        request,
        active_page="ai-report",
        page_title="AI Financial Report",
        admin_only=True,
    )


@app.get("/krs", response_class=HTMLResponse)
def krs_page(request: Request):
    return _render_app_page(
        request,
        active_page="krs",
        page_title="KRS Eligibility & Blocking",
    )
