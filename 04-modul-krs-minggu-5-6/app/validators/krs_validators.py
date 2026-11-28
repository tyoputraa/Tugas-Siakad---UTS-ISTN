from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import time

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.krs import KRS, KRSDetail, MataKuliah


@dataclass(frozen=True)
class CourseScheduleItem:
    """Representasi ringkas jadwal mata kuliah untuk pengecekan bentrok & SKS."""

    kode_mk: str
    nama_mk: str
    sks: int
    hari: str
    jam_mulai: time
    jam_selesai: time


@dataclass
class ValidationContext:
    """Konteks data yang dilewatkan sepanjang rantai Chain of Responsibility."""

    nim: str
    semester: int
    tahun_akademik: str
    existing_courses: list[CourseScheduleItem] = field(default_factory=list)
    candidate_course: CourseScheduleItem | None = None
    db: Session | None = None
    max_sks: int = 24


@dataclass(frozen=True)
class ValidationResult:
    """Hasil validasi standar dari setiap validator dalam chain."""

    valid: bool
    message: str
    failed_validator: str | None = None


class Validator(ABC):
    """Abstract base class untuk Chain of Responsibility pattern."""

    def __init__(self) -> None:
        self._next_validator: Validator | None = None

    def set_next(self, validator: "Validator") -> "Validator":
        self._next_validator = validator
        return validator

    def validate(self, context: ValidationContext) -> ValidationResult:
        result = self._check(context)
        if not result.valid:
            # Berhenti seketika (fail-fast) saat salah satu aturan gagal
            return result
        if self._next_validator is not None:
            return self._next_validator.validate(context)
        return ValidationResult(valid=True, message="Seluruh validasi KRS terpenuhi.")

    @abstractmethod
    def _check(self, context: ValidationContext) -> ValidationResult:
        """Implementasi aturan validasi spesifik pada subclass."""


class DuplicateValidator(Validator):
    """Memastikan mata kuliah yang sama tidak diambil dua kali dalam satu semester."""

    def _check(self, context: ValidationContext) -> ValidationResult:
        seen_codes: set[str] = set()
        for item in context.existing_courses:
            if item.kode_mk in seen_codes:
                return ValidationResult(
                    valid=False,
                    message=f"Mata kuliah ganda terdeteksi pada KRS: {item.kode_mk} ({item.nama_mk}).",
                    failed_validator="DuplicateValidator",
                )
            seen_codes.add(item.kode_mk)

        if context.candidate_course is not None:
            if context.candidate_course.kode_mk in seen_codes:
                return ValidationResult(
                    valid=False,
                    message=(
                        f"Mata kuliah {context.candidate_course.kode_mk} "
                        f"({context.candidate_course.nama_mk}) sudah terdaftar di KRS semester ini."
                    ),
                    failed_validator="DuplicateValidator",
                )

        return ValidationResult(valid=True, message="Tidak ada mata kuliah ganda.")


class SKSValidator(Validator):
    """Memastikan total SKS tidak melebihi batas maksimal 24 SKS per semester."""

    def _check(self, context: ValidationContext) -> ValidationResult:
        total_sks = sum(item.sks for item in context.existing_courses)
        if context.candidate_course is not None:
            total_sks += context.candidate_course.sks

        if total_sks > context.max_sks:
            return ValidationResult(
                valid=False,
                message=(
                    f"Total SKS melebihi batas maksimal ({total_sks} SKS > {context.max_sks} SKS)."
                ),
                failed_validator="SKSValidator",
            )

        return ValidationResult(
            valid=True,
            message=f"Total SKS valid ({total_sks}/{context.max_sks} SKS).",
        )


class ConflictValidator(Validator):
    """Mencegah jadwal mata kuliah bentrok pada hari dan irisan interval jam yang sama."""

    @staticmethod
    def _is_overlapping(a: CourseScheduleItem, b: CourseScheduleItem) -> bool:
        if a.hari != b.hari:
            return False
        # Dua interval [mulai, selesai) beririsan jika a.mulai < b.selesai dan b.mulai < a.selesai
        return a.jam_mulai < b.jam_selesai and b.jam_mulai < a.jam_selesai

    def _check(self, context: ValidationContext) -> ValidationResult:
        courses = list(context.existing_courses)
        if context.candidate_course is not None:
            # Periksa kandidat baru terhadap seluruh MK yang sudah ada
            for existing in courses:
                if self._is_overlapping(existing, context.candidate_course):
                    return ValidationResult(
                        valid=False,
                        message=(
                            f"Jadwal bentrok pada hari {existing.hari}: "
                            f"{context.candidate_course.kode_mk} ({context.candidate_course.jam_mulai.strftime('%H:%M')}-"
                            f"{context.candidate_course.jam_selesai.strftime('%H:%M')}) bertabrakan dengan "
                            f"{existing.kode_mk} ({existing.jam_mulai.strftime('%H:%M')}-"
                            f"{existing.jam_selesai.strftime('%H:%M')})."
                        ),
                        failed_validator="ConflictValidator",
                    )
            return ValidationResult(valid=True, message="Tidak ada jadwal bentrok.")

        # Validasi menyeluruh seluruh daftar MK yang sudah tersimpan di KRS
        for i in range(len(courses)):
            for j in range(i + 1, len(courses)):
                if self._is_overlapping(courses[i], courses[j]):
                    return ValidationResult(
                        valid=False,
                        message=(
                            f"Jadwal bentrok pada hari {courses[i].hari}: "
                            f"{courses[i].kode_mk} ({courses[i].jam_mulai.strftime('%H:%M')}-"
                            f"{courses[i].jam_selesai.strftime('%H:%M')}) bertabrakan dengan "
                            f"{courses[j].kode_mk} ({courses[j].jam_mulai.strftime('%H:%M')}-"
                            f"{courses[j].jam_selesai.strftime('%H:%M')})."
                        ),
                        failed_validator="ConflictValidator",
                    )

        return ValidationResult(valid=True, message="Tidak ada jadwal bentrok.")


def get_unmet_prerequisites(
    db: Session,
    nim: str,
    kode_mk: str,
    current_semester: int,
) -> list[dict[str, str | float | None]]:
    """
    Complex SQL Query (Tugas 5):
    Mengambil seluruh prasyarat mata kuliah X, memeriksa apakah mahasiswa Y
    sudah mengambil dan lulus (nilai >= C / bobot >= min_nilai) pada semester sebelumnya,
    dan mengembalikan daftar prasyarat yang belum terpenuhi.
    """
    query = text(
        """
        SELECT
            p.prasyarat_kode_mk AS prasyarat_kode_mk,
            mk_req.nama_mk AS prasyarat_nama_mk,
            p.min_nilai AS min_nilai,
            sn_req.bobot AS min_bobot
        FROM prerequisite p
        JOIN matakuliah mk_req
            ON mk_req.kode_mk = p.prasyarat_kode_mk
        JOIN skala_nilai sn_req
            ON sn_req.huruf = p.min_nilai
        WHERE p.kode_mk = :kode_mk
          AND NOT EXISTS (
              SELECT 1
              FROM krs k_prev
              JOIN krs_detail kd_prev
                  ON kd_prev.krs_id = k_prev.id
              JOIN skala_nilai sn_mhs
                  ON sn_mhs.huruf = kd_prev.nilai_huruf
              WHERE k_prev.nim = :nim
                AND k_prev.semester < :current_semester
                AND k_prev.status = 'APPROVED'
                AND kd_prev.kode_mk = p.prasyarat_kode_mk
                AND sn_mhs.bobot >= sn_req.bobot
          )
        ORDER BY p.prasyarat_kode_mk ASC
        """
    )
    rows = db.execute(
        query,
        {
            "kode_mk": kode_mk,
            "nim": nim,
            "current_semester": current_semester,
        },
    ).mappings().all()

    return [
        {
            "kode_mk": str(row["prasyarat_kode_mk"]),
            "nama_mk": str(row["prasyarat_nama_mk"]),
            "min_nilai": str(row["min_nilai"]),
        }
        for row in rows
    ]


class PrerequisiteValidator(Validator):
    """Memastikan mahasiswa telah lulus mata kuliah prasyarat minimal C di semester sebelumnya."""

    def _check(self, context: ValidationContext) -> ValidationResult:
        if context.db is None:
            return ValidationResult(valid=True, message="Validasi prasyarat dilewati (tanpa sesi DB).")

        courses_to_check: list[CourseScheduleItem] = []
        if context.candidate_course is not None:
            courses_to_check.append(context.candidate_course)
        else:
            courses_to_check.extend(context.existing_courses)

        for course in courses_to_check:
            unmet = get_unmet_prerequisites(
                db=context.db,
                nim=context.nim,
                kode_mk=course.kode_mk,
                current_semester=context.semester,
            )
            if unmet:
                missing_labels = ", ".join(
                    f"{item['nama_mk']} ({item['kode_mk']}, min {item['min_nilai']})"
                    for item in unmet
                )
                return ValidationResult(
                    valid=False,
                    message=f"Prasyarat tidak terpenuhi untuk {course.kode_mk}: {missing_labels}",
                    failed_validator="PrerequisiteValidator",
                )

        return ValidationResult(valid=True, message="Seluruh prasyarat mata kuliah terpenuhi.")


def build_chain() -> Validator:
    """
    Membangun rantai Chain of Responsibility untuk validasi KRS:
    DuplicateValidator -> SKSValidator -> ConflictValidator -> PrerequisiteValidator.
    """
    duplicate_validator = DuplicateValidator()
    sks_validator = SKSValidator()
    conflict_validator = ConflictValidator()
    prerequisite_validator = PrerequisiteValidator()

    duplicate_validator.set_next(sks_validator).set_next(conflict_validator).set_next(
        prerequisite_validator
    )
    return duplicate_validator


def load_krs_schedule_items(db: Session, krs: KRS) -> list[CourseScheduleItem]:
    """Mengambil daftar jadwal mata kuliah yang saat ini terdaftar pada objek KRS."""
    rows = db.execute(
        select(MataKuliah)
        .join(KRSDetail, KRSDetail.kode_mk == MataKuliah.kode_mk)
        .where(KRSDetail.krs_id == krs.id)
        .order_by(MataKuliah.kode_mk.asc())
    ).scalars().all()

    return [
        CourseScheduleItem(
            kode_mk=mk.kode_mk,
            nama_mk=mk.nama_mk,
            sks=mk.sks,
            hari=mk.hari,
            jam_mulai=mk.jam_mulai,
            jam_selesai=mk.jam_selesai,
        )
        for mk in rows
    ]
