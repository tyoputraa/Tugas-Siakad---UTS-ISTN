"""Entrypoint utama aplikasi FastAPI — Modul Nilai & Transkrip Akademik."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.core.config import settings
from app.db.database import SessionLocal, init_db
from app.db.seed import seed_database
from app.services.gpa_calculator import sync_all_students_gpa
from app.services.pdf_generator import ensure_dean_signature_png, ensure_university_logo_png
from app.web.pages import router as web_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inisialisasi tabel, trigger, view, aset placeholder, seed awal, & sinkronisasi IPK saat startup."""
    init_db()
    ensure_university_logo_png()
    ensure_dean_signature_png()
    with SessionLocal() as db:
        seed_database(db)
        sync_all_students_gpa(db)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Aplikasi Modul Nilai & Transkrip Akademik (Tugas Minggu 9) — "
        "Manajemen Nilai, Kalkulator IPS/IPK Otomatis, Generator Transkrip PDF Resmi, "
        "Validasi Aturan Bisnis Akademik, dan Audit Trail Database Trigger."
    ),
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(settings.STATIC_DIR)), name="static")
app.include_router(api_router)
app.include_router(web_router)
