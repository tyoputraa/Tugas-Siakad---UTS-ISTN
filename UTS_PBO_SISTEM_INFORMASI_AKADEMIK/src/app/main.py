from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import inspect

from app.database import SessionLocal, engine
from app.routes.krs import router as krs_router
from app.routes.pmb import router as pmb_router
from app.services.krs_service import seed_krs_data
from app.services.pmb_service import seed_reference_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Isi data master awal PMB & KRS saat aplikasi berjalan jika tabel sudah dimigrasi."""
    inspector = inspect(engine)
    with SessionLocal() as db:
        if inspector.has_table("program_studi") and inspector.has_table("jalur_masuk"):
            seed_reference_data(db)
        if (
            inspector.has_table("skala_nilai")
            and inspector.has_table("matakuliah")
            and inspector.has_table("prerequisite")
        ):
            seed_krs_data(db)
    yield


app = FastAPI(
    title="Sistem Akademik API (PMB & KRS) - Minggu 5 & 6",
    description=(
        "API Penerimaan Mahasiswa Baru (PMB) dan Kartu Rencana Studi (KRS) "
        "dengan Chain of Responsibility validation, State Machine, dan transaksi atomik."
    ),
    version="2.0.0",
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
app.include_router(krs_router)
