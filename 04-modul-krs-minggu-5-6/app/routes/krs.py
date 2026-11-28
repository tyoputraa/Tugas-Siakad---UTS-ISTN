from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.krs import KRS
from app.schemas.krs import (
    AddCourseRequest,
    ApproveKRSRequest,
    KRSDetailResponse,
    KRSResponse,
    KRSValidationResponse,
    RevisionKRSRequest,
)
from app.services.krs_service import KRSManager

router = APIRouter(prefix="/api/krs", tags=["KRS"])


def _to_krs_response(krs: KRS) -> KRSResponse:
    total_sks = sum(d.matakuliah.sks for d in krs.details if d.matakuliah is not None)
    return KRSResponse(
        id=krs.id,
        nim=krs.nim,
        semester=krs.semester,
        tahun_akademik=krs.tahun_akademik,
        status=krs.status,
        dosen_pa_id=krs.dosen_pa_id,
        catatan_revisi=krs.catatan_revisi,
        total_sks=total_sks,
        created_at=krs.created_at,
        updated_at=krs.updated_at,
        details=[KRSDetailResponse.model_validate(d) for d in krs.details],
    )


@router.post(
    "/{nim}/courses",
    response_model=KRSResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah mata kuliah ke KRS mahasiswa",
    description=(
        "Menambahkan mata kuliah ke KRS mahasiswa dengan menjalankan Chain of Responsibility "
        "(duplikat, maksimal 24 SKS, bentrok jadwal, dan validasi prasyarat minimal nilai C)."
    ),
)
def add_course_endpoint(
    nim: str,
    payload: AddCourseRequest,
    db: Session = Depends(get_db),
) -> KRSResponse:
    manager = KRSManager(db)
    krs = manager.add_course(
        nim=nim,
        kode_mk=payload.kode_mk,
        semester=payload.semester,
        tahun_akademik=payload.tahun_akademik,
    )
    return _to_krs_response(krs)


@router.delete(
    "/{nim}/courses/{kode_mk}",
    response_model=KRSResponse,
    status_code=status.HTTP_200_OK,
    summary="Hapus mata kuliah dari KRS mahasiswa",
    description="Menghapus mata kuliah dari KRS selama status masih DRAFT atau REVISION.",
)
def remove_course_endpoint(
    nim: str,
    kode_mk: str,
    semester: int = Query(default=2, ge=1, le=14),
    tahun_akademik: str = Query(default="2026/2027", min_length=9, max_length=9),
    db: Session = Depends(get_db),
) -> KRSResponse:
    manager = KRSManager(db)
    krs = manager.remove_course(
        nim=nim,
        kode_mk=kode_mk,
        semester=semester,
        tahun_akademik=tahun_akademik,
    )
    return _to_krs_response(krs)


@router.get(
    "/{nim}",
    response_model=KRSResponse,
    status_code=status.HTTP_200_OK,
    summary="Lihat detail KRS mahasiswa",
    description="Mengambil informasi lengkap KRS mahasiswa beserta daftar mata kuliah dan total SKS.",
)
def get_krs_endpoint(
    nim: str,
    semester: int = Query(default=2, ge=1, le=14),
    tahun_akademik: str = Query(default="2026/2027", min_length=9, max_length=9),
    db: Session = Depends(get_db),
) -> KRSResponse:
    manager = KRSManager(db)
    krs = manager.get_or_create_krs(
        nim=nim,
        semester=semester,
        tahun_akademik=tahun_akademik,
    )
    return _to_krs_response(krs)


@router.post(
    "/{nim}/validate",
    response_model=KRSValidationResponse,
    status_code=status.HTTP_200_OK,
    summary="Validasi seluruh aturan KRS mahasiswa",
    description="Menjalankan Chain of Responsibility untuk memeriksa kelayakan KRS sebelum disubmit.",
)
def validate_krs_endpoint(
    nim: str,
    semester: int = Query(default=2, ge=1, le=14),
    tahun_akademik: str = Query(default="2026/2027", min_length=9, max_length=9),
    db: Session = Depends(get_db),
) -> KRSValidationResponse:
    manager = KRSManager(db)
    result = manager.validate_krs(
        nim=nim,
        semester=semester,
        tahun_akademik=tahun_akademik,
    )
    return KRSValidationResponse(
        nim=nim,
        semester=semester,
        tahun_akademik=tahun_akademik,
        valid=result.valid,
        message=result.message,
        failed_validator=result.failed_validator,
    )


@router.post(
    "/{nim}/submit",
    response_model=KRSResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit KRS mahasiswa",
    description="Mengubah status KRS dari DRAFT atau REVISION menjadi SUBMITTED setelah lolos seluruh validasi.",
)
def submit_krs_endpoint(
    nim: str,
    semester: int = Query(default=2, ge=1, le=14),
    tahun_akademik: str = Query(default="2026/2027", min_length=9, max_length=9),
    db: Session = Depends(get_db),
) -> KRSResponse:
    manager = KRSManager(db)
    krs = manager.submit_krs(
        nim=nim,
        semester=semester,
        tahun_akademik=tahun_akademik,
    )
    return _to_krs_response(krs)


@router.post(
    "/{nim}/approve",
    response_model=KRSResponse,
    status_code=status.HTTP_200_OK,
    summary="Persetujuan KRS oleh Dosen PA",
    description="Mengubah status KRS dari SUBMITTED menjadi APPROVED oleh Dosen Pembimbing Akademik.",
)
def approve_krs_endpoint(
    nim: str,
    payload: ApproveKRSRequest,
    db: Session = Depends(get_db),
) -> KRSResponse:
    manager = KRSManager(db)
    krs = manager.approve_krs(
        nim=nim,
        dosen_pa_id=payload.dosen_pa_id,
        semester=payload.semester,
        tahun_akademik=payload.tahun_akademik,
    )
    return _to_krs_response(krs)


@router.post(
    "/{nim}/revision",
    response_model=KRSResponse,
    status_code=status.HTTP_200_OK,
    summary="Kembalikan KRS untuk revisi oleh Dosen PA",
    description="Mengubah status KRS dari SUBMITTED menjadi REVISION agar mahasiswa dapat memperbaiki pilihan MK.",
)
def revision_krs_endpoint(
    nim: str,
    payload: RevisionKRSRequest,
    db: Session = Depends(get_db),
) -> KRSResponse:
    manager = KRSManager(db)
    krs = manager.request_revision(
        nim=nim,
        dosen_pa_id=payload.dosen_pa_id,
        catatan=payload.catatan_revisi,
        semester=payload.semester,
        tahun_akademik=payload.tahun_akademik,
    )
    return _to_krs_response(krs)
