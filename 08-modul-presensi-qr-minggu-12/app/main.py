"""Entry point FastAPI Sistem Presensi Mahasiswa Berbasis QR Code."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.database import SessionLocal, init_db_tables
from app.exceptions import AttendanceAppError, RateLimitExceededError
from app.routers.attendance import router as attendance_router
from app.seed import seed_demo_data

APP_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inisialisasi tabel dan data demo secara otomatis saat aplikasi dimulai."""
    init_db_tables()
    with SessionLocal() as db:
        seed_demo_data(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Sistem Presensi Mahasiswa Berbasis QR Code (PBO Minggu 12) — "
            "JWT HS256, anti-replay, validasi jadwal & enrollment, laporan kehadiran, "
            "export Excel, dan AI Attendance Insights."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
    app.include_router(attendance_router)

    @app.exception_handler(AttendanceAppError)
    async def handle_domain_error(_request: Request, exc: AttendanceAppError) -> JSONResponse:
        headers = {}
        if isinstance(exc, RateLimitExceededError):
            headers["Retry-After"] = str(exc.retry_after)
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_response_dict(),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            f"{'.'.join(str(loc) for loc in e.get('loc', []) if loc != 'body')}: {e.get('msg')}"
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "status": "ditolak",
                "error_code": "INVALID_INPUT",
                "message": "Input permintaan tidak valid: " + "; ".join(errors),
                "details": {"validation_errors": errors},
            },
        )

    @app.get("/health", tags=["System"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "app": settings.app_name}

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def serve_ui(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"app_name": settings.app_name},
        )

    return app


app = create_app()
