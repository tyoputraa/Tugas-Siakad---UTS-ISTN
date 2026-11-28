from datetime import date, time

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.calon_mahasiswa import CalonMahasiswa, StatusPendaftaran
from app.models.krs import KRS, KRSDetail, KRSStatus, MataKuliah, Prerequisite, SkalaNilai
from app.services.krs_state import InvalidStateTransitionError, transition
from app.validators.krs_validators import (
    CourseScheduleItem,
    ValidationContext,
    ValidationResult,
    build_chain,
    get_unmet_prerequisites,
    load_krs_schedule_items,
)


def seed_krs_data(db: Session) -> None:
    """
    Mengisi data master & dummy untuk pengujian sistem KRS:
    1. Skala Nilai (A s.d. E)
    2. Katalog Mata Kuliah (termasuk skenario prasyarat, jadwal bentrok, dan variasi SKS)
    3. Aturan Prerequisite
    4. Mahasiswa dummy aktif (NIM 2025001-0001 & 2025001-0002) beserta riwayat nilai semester 1
    """
    if db.scalar(select(SkalaNilai.huruf).limit(1)) is None:
        db.add_all(
            [
                SkalaNilai(huruf="A", bobot=4.00, keterangan="Sangat Baik"),
                SkalaNilai(huruf="AB", bobot=3.50, keterangan="Baik Sekali"),
                SkalaNilai(huruf="B", bobot=3.00, keterangan="Baik"),
                SkalaNilai(huruf="BC", bobot=2.50, keterangan="Cukup Baik"),
                SkalaNilai(huruf="C", bobot=2.00, keterangan="Cukup"),
                SkalaNilai(huruf="D", bobot=1.00, keterangan="Kurang"),
                SkalaNilai(huruf="E", bobot=0.00, keterangan="Gagal"),
            ]
        )
        db.flush()

    if db.scalar(select(MataKuliah.kode_mk).limit(1)) is None:
        db.add_all(
            [
                MataKuliah(
                    kode_mk="IF101",
                    nama_mk="Kalkulus I",
                    sks=4,
                    semester_paket=1,
                    hari="Senin",
                    jam_mulai=time(8, 0),
                    jam_selesai=time(10, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF102",
                    nama_mk="Algoritma & Pemrograman",
                    sks=4,
                    semester_paket=1,
                    hari="Selasa",
                    jam_mulai=time(8, 0),
                    jam_selesai=time(10, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF201",
                    nama_mk="Kalkulus II",
                    sks=4,
                    semester_paket=2,
                    hari="Senin",
                    jam_mulai=time(8, 0),
                    jam_selesai=time(10, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF202",
                    nama_mk="Struktur Data",
                    sks=4,
                    semester_paket=2,
                    hari="Selasa",
                    jam_mulai=time(8, 0),
                    jam_selesai=time(10, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF203",
                    nama_mk="Basis Data",
                    sks=3,
                    semester_paket=2,
                    hari="Rabu",
                    jam_mulai=time(10, 0),
                    jam_selesai=time(12, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF204",
                    nama_mk="Sistem Digital",
                    sks=3,
                    semester_paket=2,
                    hari="Rabu",
                    jam_mulai=time(11, 0),  # Sengaja bentrok dengan IF203 (Rabu 10:00-12:30)
                    jam_selesai=time(13, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF205",
                    nama_mk="Aljabar Linear",
                    sks=3,
                    semester_paket=2,
                    hari="Kamis",
                    jam_mulai=time(8, 0),
                    jam_selesai=time(10, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF206",
                    nama_mk="Arsitektur Komputer",
                    sks=3,
                    semester_paket=2,
                    hari="Kamis",
                    jam_mulai=time(13, 0),
                    jam_selesai=time(15, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF207",
                    nama_mk="Jaringan Komputer",
                    sks=3,
                    semester_paket=2,
                    hari="Jumat",
                    jam_mulai=time(8, 0),
                    jam_selesai=time(10, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF208",
                    nama_mk="Rekayasa Perangkat Lunak",
                    sks=3,
                    semester_paket=2,
                    hari="Jumat",
                    jam_mulai=time(13, 0),
                    jam_selesai=time(15, 30),
                    kuota=40,
                ),
                MataKuliah(
                    kode_mk="IF209",
                    nama_mk="Statistika & Probabilitas",
                    sks=3,
                    semester_paket=2,
                    hari="Sabtu",
                    jam_mulai=time(8, 0),
                    jam_selesai=time(10, 30),
                    kuota=40,
                ),
            ]
        )
        db.flush()

    if db.scalar(select(Prerequisite.id).limit(1)) is None:
        db.add_all(
            [
                Prerequisite(kode_mk="IF201", prasyarat_kode_mk="IF101", min_nilai="C"),
                Prerequisite(kode_mk="IF202", prasyarat_kode_mk="IF102", min_nilai="C"),
            ]
        )
        db.flush()

    # Mahasiswa dummy 1: Lulus Kalkulus I (B), tetapi Algoritma & Pemrograman nilainya D (tidak lulus prasyarat)
    nim_1 = "2025001-0001"
    mhs_1 = db.scalar(select(CalonMahasiswa).where(CalonMahasiswa.nim == nim_1))
    if mhs_1 is None:
        mhs_1 = CalonMahasiswa(
            nama_lengkap="Andi Pratama",
            email="andi.pratama@kampus.ac.id",
            phone="081234567801",
            tanggal_lahir=date(2006, 4, 12),
            alamat="Jl. Kampus No. 1",
            program_studi_id=1,
            jalur_masuk_id=1,
            status=StatusPendaftaran.APPROVED.value,
            nim=nim_1,
        )
        db.add(mhs_1)
        db.flush()

    krs_sem1 = db.scalar(
        select(KRS).where(KRS.nim == nim_1, KRS.semester == 1, KRS.tahun_akademik == "2025/2026")
    )
    if krs_sem1 is None:
        krs_sem1 = KRS(
            nim=nim_1,
            semester=1,
            tahun_akademik="2025/2026",
            status=KRSStatus.APPROVED.value,
            dosen_pa_id="DSN-001",
        )
        db.add(krs_sem1)
        db.flush()
        db.add_all(
            [
                KRSDetail(krs_id=krs_sem1.id, kode_mk="IF101", nilai_huruf="B"),
                KRSDetail(krs_id=krs_sem1.id, kode_mk="IF102", nilai_huruf="D"),
            ]
        )

    db.commit()


class KRSManager:
    """
    Service layer untuk pengelolaan Kartu Rencana Studi (KRS):
    - Transaksi atomik pada setiap mutasi data
    - Validasi menggunakan Chain of Responsibility
    - Manajemen status menggunakan State Machine
    """

    DEFAULT_SEMESTER = 2
    DEFAULT_TAHUN_AKADEMIK = "2026/2027"

    def __init__(self, db: Session) -> None:
        self.db = db

    def _begin_write_transaction(self) -> None:
        """Memulai transaksi database eksplisit agar mutasi berjalan atomik."""
        if self.db.bind is not None and self.db.bind.dialect.name == "sqlite":
            if self.db.in_transaction():
                self.db.commit()
            self.db.execute(text("BEGIN IMMEDIATE"))

    def _ensure_mahasiswa_exists(self, nim: str) -> CalonMahasiswa:
        mahasiswa = self.db.scalar(
            select(CalonMahasiswa).where(CalonMahasiswa.nim == nim)
        )
        if mahasiswa is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Mahasiswa dengan NIM '{nim}' tidak ditemukan.",
            )
        return mahasiswa

    def get_or_create_krs(
        self,
        nim: str,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> KRS:
        self._ensure_mahasiswa_exists(nim)
        krs = self.db.scalar(
            select(KRS)
            .options(joinedload(KRS.details).joinedload(KRSDetail.matakuliah))
            .where(
                KRS.nim == nim,
                KRS.semester == semester,
                KRS.tahun_akademik == tahun_akademik,
            )
        )
        if krs is not None:
            return krs

        krs = KRS(
            nim=nim,
            semester=semester,
            tahun_akademik=tahun_akademik,
            status=KRSStatus.DRAFT.value,
        )
        self.db.add(krs)
        self.db.commit()
        return self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

    def get_krs(
        self,
        nim: str,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> KRS:
        self._ensure_mahasiswa_exists(nim)
        krs = self.db.scalar(
            select(KRS)
            .options(joinedload(KRS.details).joinedload(KRSDetail.matakuliah))
            .where(
                KRS.nim == nim,
                KRS.semester == semester,
                KRS.tahun_akademik == tahun_akademik,
            )
        )
        if krs is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"KRS untuk NIM '{nim}' pada semester {semester} ({tahun_akademik}) belum dibuat.",
            )
        return krs

    def add_course(
        self,
        nim: str,
        kode_mk: str,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> KRS:
        """Menambahkan mata kuliah ke KRS dengan validasi penuh & transaksi atomik."""
        try:
            self._begin_write_transaction()
            self._ensure_mahasiswa_exists(nim)

            krs = self.db.scalar(
                select(KRS).where(
                    KRS.nim == nim,
                    KRS.semester == semester,
                    KRS.tahun_akademik == tahun_akademik,
                )
            )
            if krs is None:
                krs = KRS(
                    nim=nim,
                    semester=semester,
                    tahun_akademik=tahun_akademik,
                    status=KRSStatus.DRAFT.value,
                )
                self.db.add(krs)
                self.db.flush()

            # Hanya boleh menambah MK saat status DRAFT atau REVISION
            if krs.status not in {KRSStatus.DRAFT.value, KRSStatus.REVISION.value}:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Tidak dapat menambah mata kuliah karena status KRS saat ini '{krs.status}'.",
                )

            mk = self.db.get(MataKuliah, kode_mk.upper())
            if mk is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Mata kuliah '{kode_mk}' tidak ditemukan.",
                )

            existing_items = load_krs_schedule_items(self.db, krs)
            candidate_item = CourseScheduleItem(
                kode_mk=mk.kode_mk,
                nama_mk=mk.nama_mk,
                sks=mk.sks,
                hari=mk.hari,
                jam_mulai=mk.jam_mulai,
                jam_selesai=mk.jam_selesai,
            )

            chain = build_chain()
            validation = chain.validate(
                ValidationContext(
                    nim=nim,
                    semester=semester,
                    tahun_akademik=tahun_akademik,
                    existing_courses=existing_items,
                    candidate_course=candidate_item,
                    db=self.db,
                )
            )
            if not validation.valid:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=validation.message,
                )

            self.db.add(KRSDetail(krs_id=krs.id, kode_mk=mk.kode_mk))
            self.db.commit()
            return self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

        except HTTPException:
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Mata kuliah sudah terdaftar di KRS (constraint database).",
            ) from exc
        except Exception:
            self.db.rollback()
            raise

    def remove_course(
        self,
        nim: str,
        kode_mk: str,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> KRS:
        """Menghapus mata kuliah dari KRS (hanya diizinkan saat DRAFT atau REVISION)."""
        try:
            self._begin_write_transaction()
            krs = self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

            if krs.status not in {KRSStatus.DRAFT.value, KRSStatus.REVISION.value}:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Tidak dapat menghapus mata kuliah karena status KRS saat ini '{krs.status}'.",
                )

            detail = self.db.scalar(
                select(KRSDetail).where(
                    KRSDetail.krs_id == krs.id,
                    KRSDetail.kode_mk == kode_mk.upper(),
                )
            )
            if detail is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Mata kuliah '{kode_mk}' tidak ditemukan dalam KRS mahasiswa.",
                )

            self.db.delete(detail)
            self.db.commit()
            return self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

        except HTTPException:
            self.db.rollback()
            raise
        except Exception:
            self.db.rollback()
            raise

    def validate_krs(
        self,
        nim: str,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> ValidationResult:
        """Memeriksa seluruh aturan KRS menggunakan Chain of Responsibility."""
        krs = self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)
        existing_items = load_krs_schedule_items(self.db, krs)

        if not existing_items:
            return ValidationResult(
                valid=False,
                message="KRS masih kosong. Pilih minimal 1 mata kuliah sebelum submit.",
                failed_validator="EmptyKRSValidator",
            )

        chain = build_chain()
        return chain.validate(
            ValidationContext(
                nim=nim,
                semester=semester,
                tahun_akademik=tahun_akademik,
                existing_courses=existing_items,
                candidate_course=None,
                db=self.db,
            )
        )

    def submit_krs(
        self,
        nim: str,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> KRS:
        """Mengubah status DRAFT/REVISION -> SUBMITTED jika seluruh validasi lulus."""
        try:
            self._begin_write_transaction()
            krs = self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

            validation = self.validate_krs(
                nim=nim,
                semester=semester,
                tahun_akademik=tahun_akademik,
            )
            if not validation.valid:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=validation.message,
                )

            transition(krs, KRSStatus.SUBMITTED)
            self.db.commit()
            return self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

        except InvalidStateTransitionError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except HTTPException:
            self.db.rollback()
            raise
        except Exception:
            self.db.rollback()
            raise

    def approve_krs(
        self,
        nim: str,
        dosen_pa_id: str,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> KRS:
        """Menyetujui KRS (hanya menerima status SUBMITTED -> APPROVED)."""
        try:
            self._begin_write_transaction()
            krs = self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

            transition(krs, KRSStatus.APPROVED)
            krs.dosen_pa_id = dosen_pa_id
            krs.catatan_revisi = None
            self.db.commit()
            return self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

        except InvalidStateTransitionError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except HTTPException:
            self.db.rollback()
            raise
        except Exception:
            self.db.rollback()
            raise

    def request_revision(
        self,
        nim: str,
        dosen_pa_id: str,
        catatan: str | None = None,
        semester: int = DEFAULT_SEMESTER,
        tahun_akademik: str = DEFAULT_TAHUN_AKADEMIK,
    ) -> KRS:
        """Mengembalikan KRS dari SUBMITTED -> REVISION oleh Dosen PA."""
        try:
            self._begin_write_transaction()
            krs = self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

            transition(krs, KRSStatus.REVISION)
            krs.dosen_pa_id = dosen_pa_id
            krs.catatan_revisi = catatan
            self.db.commit()
            return self.get_krs(nim=nim, semester=semester, tahun_akademik=tahun_akademik)

        except InvalidStateTransitionError as exc:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except HTTPException:
            self.db.rollback()
            raise
        except Exception:
            self.db.rollback()
            raise

    def check_course_prerequisites(
        self,
        nim: str,
        kode_mk: str,
        semester: int = DEFAULT_SEMESTER,
    ) -> list[dict[str, str | float | None]]:
        """Memeriksa daftar prasyarat mata kuliah yang belum terpenuhi oleh mahasiswa."""
        self._ensure_mahasiswa_exists(nim)
        mk = self.db.get(MataKuliah, kode_mk.upper())
        if mk is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Mata kuliah '{kode_mk}' tidak ditemukan.",
            )
        return get_unmet_prerequisites(
            db=self.db,
            nim=nim,
            kode_mk=mk.kode_mk,
            current_semester=semester,
        )
