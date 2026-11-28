from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import inspect

from app.database import SessionLocal, engine
from app.routes.pmb import router as pmb_router
from app.services.pmb_service import seed_reference_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Isi data master awal saat aplikasi berjalan jika tabel sudah dimigrasi."""
    inspector = inspect(engine)
    if inspector.has_table("program_studi") and inspector.has_table("jalur_masuk"):
        with SessionLocal() as db:
            seed_reference_data(db)
    yield


app = FastAPI(
    title="Sistem PMB API - Minggu 3 & 4",
    description=(
        "API Penerimaan Mahasiswa Baru (PMB) untuk registrasi calon mahasiswa, "
        "persetujuan & generator NIM otomatis, pengecekan status, dan statistik."
    ),
    version="1.1.0",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Kembalikan HTTP 400 Bad Request untuk kesalahan validasi input."""
    errors = [
        {
            "field": ".".join(str(part) for part in err.get("loc", [])),
            "message": err.get("msg", "Input tidak valid"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "detail": "Validasi input gagal.",
            "errors": errors,
        },
    )


app.include_router(pmb_router)
