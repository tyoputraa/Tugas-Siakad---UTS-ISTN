import time
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import case, func, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, joinedload

from app.models import CalonMahasiswa, JalurMasuk, ProgramStudi, StatusPendaftaran
from app.schemas.pmb import (
    JalurStatsItem,
    PmbRegisterRequest,
    PmbStatsResponse,
    ProdiStatsItem,
)
from app.services.nim_generator import generate_nim


def seed_reference_data(db: Session) -> None:
    """Isi data master awal program_studi dan jalur_masuk jika tabel masih kosong."""
    has_prodi = db.scalar(select(ProgramStudi.id).limit(1))
    if has_prodi is None:
        db.add_all(
            [
                ProgramStudi(
                    kode="001",
                    nama="Teknik Informatika",
                    fakultas="Fakultas Ilmu Komputer",
                ),
                ProgramStudi(
                    kode="002",
                    nama="Sistem Informasi",
                    fakultas="Fakultas Ilmu Komputer",
                ),
                ProgramStudi(
                    kode="003",
                    nama="Teknik Elektro",
                    fakultas="Fakultas Teknik",
                ),
            ]
        )

    has_jalur = db.scalar(select(JalurMasuk.id).limit(1))
    if has_jalur is None:
        db.add_all(
            [
                JalurMasuk(
                    kode="SNBP",
                    nama="Seleksi Nasional Berdasarkan Prestasi",
                    deskripsi="Jalur masuk berdasarkan prestasi akademik dan portofolio.",
                ),
                JalurMasuk(
                    kode="SNBT",
                    nama="Seleksi Nasional Berdasarkan Tes",
                    deskripsi="Jalur masuk melalui ujian tulis berbasis komputer.",
                ),
                JalurMasuk(
                    kode="MANDIRI",
                    nama="Seleksi Mandiri",
                    deskripsi="Jalur seleksi masuk yang diselenggarakan oleh perguruan tinggi.",
                ),
            ]
        )

    db.commit()


def register_calon_mahasiswa(
    db: Session,
    payload: PmbRegisterRequest,
) -> CalonMahasiswa:
    """Daftarkan calon mahasiswa baru dengan status awal 'pending'."""
    existing_email = db.scalar(
        select(CalonMahasiswa).where(CalonMahasiswa.email == payload.email)
    )
    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email sudah terdaftar.",
        )

    program_studi = db.get(ProgramStudi, payload.program_studi_id)
    if program_studi is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Program studi tidak ditemukan.",
        )

    jalur_masuk = db.get(JalurMasuk, payload.jalur_masuk_id)
    if jalur_masuk is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Jalur masuk tidak ditemukan.",
        )

    calon = CalonMahasiswa(
        nama_lengkap=payload.nama_lengkap,
        email=payload.email,
        phone=payload.phone,
        tanggal_lahir=payload.tanggal_lahir,
        alamat=payload.alamat,
        program_studi_id=payload.program_studi_id,
        jalur_masuk_id=payload.jalur_masuk_id,
        status=StatusPendaftaran.PENDING.value,
    )

    try:
        db.add(calon)
        db.commit()
        db.refresh(calon)
    except IntegrityError as exc:
        db.rollback()
        message = str(exc.orig).lower()
        if "email" in message or "unique" in message:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email sudah terdaftar.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Data pendaftaran melanggar constraint database.",
        ) from exc

    return calon


def approve_calon_mahasiswa(
    db: Session,
    calon_id: int,
    tahun: int | None = None,
) -> CalonMahasiswa:
    """
    Menyetujui pendaftaran calon mahasiswa dan menghasilkan NIM secara otomatis.
    Mendukung idempotency (approve ulang mengembalikan NIM lama) dan
    aman dari race condition menggunakan BEGIN IMMEDIATE + retry pada SQLite.
    """
    admission_year = tahun if tahun is not None else datetime.now(UTC).year
    max_attempts = 5

    for attempt in range(max_attempts):
        try:
            if db.bind is not None and db.bind.dialect.name == "sqlite":
                if db.in_transaction():
                    db.rollback()
                db.execute(text("BEGIN IMMEDIATE"))

            calon = db.scalar(
                select(CalonMahasiswa)
                .options(
                    joinedload(CalonMahasiswa.program_studi),
                    joinedload(CalonMahasiswa.jalur_masuk),
                )
                .where(CalonMahasiswa.id == calon_id)
            )
            if calon is None:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Calon mahasiswa tidak ditemukan.",
                )

            if calon.status == StatusPendaftaran.REJECTED.value:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Pendaftar yang sudah ditolak tidak dapat disetujui.",
                )

            # Idempotent: jika sudah approved dan sudah memiliki NIM, kembalikan data yang sama.
            if calon.status == StatusPendaftaran.APPROVED.value and calon.nim is not None:
                db.rollback()
                return calon

            if calon.program_studi is None:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Data program studi pendaftar tidak valid.",
                )

            calon.nim = generate_nim(
                tahun=admission_year,
                kode_prodi=calon.program_studi.kode,
                db=db,
            )
            calon.status = StatusPendaftaran.APPROVED.value
            if calon.approved_at is None:
                calon.approved_at = datetime.now(UTC)

            db.commit()
            db.refresh(calon)
            return calon

        except HTTPException:
            raise
        except ValueError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except (IntegrityError, OperationalError) as exc:
            db.rollback()
            if attempt == max_attempts - 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Konflik transaksi saat menghasilkan NIM, silakan coba lagi.",
                ) from exc
            time.sleep(0.05 * (attempt + 1))

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Gagal memproses persetujuan pendaftaran.",
    )


def get_calon_mahasiswa_status(db: Session, calon_id: int) -> CalonMahasiswa:
    """Mengambil status pendaftaran calon mahasiswa berdasarkan ID."""
    calon = db.scalar(
        select(CalonMahasiswa)
        .options(
            joinedload(CalonMahasiswa.program_studi),
            joinedload(CalonMahasiswa.jalur_masuk),
        )
        .where(CalonMahasiswa.id == calon_id)
    )
    if calon is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calon mahasiswa tidak ditemukan.",
        )
    return calon


def get_pmb_stats(db: Session) -> PmbStatsResponse:
    """Menghitung statistik pendaftaran langsung dari database."""
    summary_row = db.execute(
        select(
            func.count(CalonMahasiswa.id).label("total"),
            func.coalesce(
                func.sum(
                    case(
                        (CalonMahasiswa.status == StatusPendaftaran.PENDING.value, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("pending"),
            func.coalesce(
                func.sum(
                    case(
                        (CalonMahasiswa.status == StatusPendaftaran.APPROVED.value, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("approved"),
            func.coalesce(
                func.sum(
                    case(
                        (CalonMahasiswa.status == StatusPendaftaran.REJECTED.value, 1),
                        else_=0,
                    )
                ),
                0,
            ).label("rejected"),
        )
    ).one()

    prodi_rows = db.execute(
        select(
            ProgramStudi.id,
            ProgramStudi.kode,
            ProgramStudi.nama,
            func.count(CalonMahasiswa.id).label("jumlah"),
        )
        .outerjoin(CalonMahasiswa, CalonMahasiswa.program_studi_id == ProgramStudi.id)
        .group_by(ProgramStudi.id, ProgramStudi.kode, ProgramStudi.nama)
        .order_by(ProgramStudi.id.asc())
    ).all()

    jalur_rows = db.execute(
        select(
            JalurMasuk.id,
            JalurMasuk.kode,
            JalurMasuk.nama,
            func.count(CalonMahasiswa.id).label("jumlah"),
        )
        .outerjoin(CalonMahasiswa, CalonMahasiswa.jalur_masuk_id == JalurMasuk.id)
        .group_by(JalurMasuk.id, JalurMasuk.kode, JalurMasuk.nama)
        .order_by(JalurMasuk.id.asc())
    ).all()

    return PmbStatsResponse(
        total_pendaftar=int(summary_row.total or 0),
        pending=int(summary_row.pending or 0),
        approved=int(summary_row.approved or 0),
        rejected=int(summary_row.rejected or 0),
        per_program_studi=[
            ProdiStatsItem(
                program_studi_id=row.id,
                kode=row.kode,
                nama=row.nama,
                jumlah=int(row.jumlah),
            )
            for row in prodi_rows
        ],
        per_jalur_masuk=[
            JalurStatsItem(
                jalur_masuk_id=row.id,
                kode=row.kode,
                nama=row.nama,
                jumlah=int(row.jumlah),
            )
            for row in jalur_rows
        ],
    )
