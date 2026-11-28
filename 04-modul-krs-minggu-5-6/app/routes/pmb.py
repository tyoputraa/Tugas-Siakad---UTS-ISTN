from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.pmb import (
    PmbApproveRequest,
    PmbApproveResponse,
    PmbRegisterRequest,
    PmbRegisterResponse,
    PmbStatsResponse,
    PmbStatusResponse,
)
from app.services.pmb_service import (
    approve_calon_mahasiswa,
    get_calon_mahasiswa_status,
    get_pmb_stats,
    register_calon_mahasiswa,
)

router = APIRouter(prefix="/api/pmb", tags=["PMB"])


@router.post(
    "/register",
    response_model=PmbRegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Daftar calon mahasiswa baru",
    description=(
        "Menerima data pendaftaran calon mahasiswa, memvalidasi input, "
        "menyimpan data ke database dengan status awal 'pending', "
        "dan menolak email duplikat dengan HTTP 409."
    ),
)
def register_endpoint(
    payload: PmbRegisterRequest,
    db: Session = Depends(get_db),
) -> PmbRegisterResponse:
    calon = register_calon_mahasiswa(db=db, payload=payload)
    return PmbRegisterResponse.model_validate(calon)


@router.put(
    "/approve/{id}",
    response_model=PmbApproveResponse,
    status_code=status.HTTP_200_OK,
    summary="Setujui pendaftaran & generate NIM otomatis",
    description=(
        "Mengubah status calon mahasiswa menjadi 'approved' dan menghasilkan NIM "
        "format YYYYKKK-NNNN secara idempotent dan aman dari race condition."
    ),
)
def approve_endpoint(
    id: int,
    payload: PmbApproveRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> PmbApproveResponse:
    tahun = payload.tahun if payload is not None else None
    calon = approve_calon_mahasiswa(db=db, calon_id=id, tahun=tahun)
    return PmbApproveResponse.model_validate(calon)


@router.get(
    "/status/{id}",
    response_model=PmbStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Cek status pendaftaran calon mahasiswa",
    description="Menampilkan detail pendaftar, program studi, jalur masuk, status, dan NIM jika sudah disetujui.",
)
def status_endpoint(
    id: int,
    db: Session = Depends(get_db),
) -> PmbStatusResponse:
    calon = get_calon_mahasiswa_status(db=db, calon_id=id)
    return PmbStatusResponse.model_validate(calon)


@router.get(
    "/stats",
    response_model=PmbStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Statistik dashboard pendaftaran PMB",
    description="Menampilkan total pendaftar, jumlah per status, per program studi, dan per jalur masuk.",
)
def stats_endpoint(
    db: Session = Depends(get_db),
) -> PmbStatsResponse:
    return get_pmb_stats(db=db)
