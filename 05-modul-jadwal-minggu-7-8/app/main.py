"""FastAPI application entrypoint, domain exception handlers, and static admin dashboard serving."""

from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.database import Base, engine
from app.exceptions import DomainError
from app.routers import master_data, operations, schedules

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Sistem Penjadwalan Kuliah & Deteksi Bentrok Otomatis (PBO Minggu 7-8). "
            "Dilengkapi Sweep Line & Interval Tree Conflict Detection, Observer Pattern, "
            "AI Rescheduling tervalidasi, Transaction/Locking, dan Integrasi KRS."
        ),
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Ensure tables exist if started directly without alembic
    Base.metadata.create_all(bind=engine)

    # Register domain exception handlers
    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = jsonable_encoder(
            exc.errors(), custom_encoder={Exception: lambda e: str(e)}
        )
        return JSONResponse(
            status_code=422,
            content={
                "error": "VALIDATION_ERROR",
                "message": "Validasi input gagal. Periksa kembali data yang dikirim.",
                "details": safe_errors,
            },
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(
        _request: Request, exc: IntegrityError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={
                "error": "DUPLICATE_OR_INTEGRITY_ERROR",
                "message": "Data melanggar batasan unik atau integritas relasi database.",
                "details": str(exc.orig),
            },
        )

    # Register API routers
    app.include_router(schedules.router)
    app.include_router(master_data.router)
    app.include_router(operations.router)

    @app.get("/api/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "app": settings.app_name}

    # Serve Admin Dashboard SPA
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
