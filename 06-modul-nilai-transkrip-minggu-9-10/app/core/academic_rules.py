"""Aturan akademik yang terpusat dan mudah dikonfigurasi.

Catatan Konversi Nilai Huruf ke Nilai Angka:
Sesuai ketentuan dokumen tugas Minggu 9:
- Nilai huruf yang valid: A, B, C, D, E
- Batas kelulusan mata kuliah: minimal nilai D dengan nilai angka 2.0
- Oleh karena itu, skala nilai dikonfigurasi secara konsisten dan monotonik:
  A = 4.0, B = 3.0, C = 2.5, D = 2.0 (Lulus), E = 0.0 (Tidak Lulus).
  Seluruh bobot dan ambang predikat dikelola di satu tempat agar mudah diubah.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


# Konversi nilai huruf ke nilai angka (bobot mutu)
GRADE_SCALE: Dict[str, float] = {
    "A": 4.0,
    "B": 3.0,
    "C": 2.5,
    "D": 2.0,
    "E": 0.0,
}

GRADE_DESCRIPTIONS: Dict[str, str] = {
    "A": "Sangat Baik (Lulus)",
    "B": "Baik (Lulus)",
    "C": "Cukup Baik (Lulus)",
    "D": "Cukup / Batas Minimal Lulus",
    "E": "Gagal / Tidak Lulus",
}

VALID_LETTER_GRADES: tuple[str, ...] = ("A", "B", "C", "D", "E")

# Batas minimal kelulusan mata kuliah sesuai ketentuan PDF: minimal D dengan nilai angka 2.0
MIN_PASSING_LETTER: str = "D"
MIN_PASSING_NUMERIC: float = 2.0

# Batas minimal presensi untuk dapat diinput nilai
MIN_ATTENDANCE_PCT: float = 75.0
MAX_ATTENDANCE_PCT: float = 100.0


@dataclass(frozen=True)
class PredicateRule:
    min_ipk: float
    label: str
    badge: str
    description: str


# Konfigurasi predikat kelulusan (urutkan dari IPK tertinggi ke terendah)
GRADUATION_PREDICATES: List[PredicateRule] = [
    PredicateRule(
        min_ipk=3.50,
        label="Cum Laude",
        badge="emerald",
        description="Dengan Pujian (IPK ≥ 3.50)",
    ),
    PredicateRule(
        min_ipk=3.00,
        label="Sangat Memuaskan",
        badge="blue",
        description="IPK 3.00 – 3.49",
    ),
    PredicateRule(
        min_ipk=2.75,
        label="Memuaskan",
        badge="indigo",
        description="IPK 2.75 – 2.99",
    ),
    PredicateRule(
        min_ipk=2.00,
        label="Cukup",
        badge="amber",
        description="IPK 2.00 – 2.74",
    ),
    PredicateRule(
        min_ipk=0.00,
        label="Perlu Perbaikan",
        badge="rose",
        description="IPK < 2.00",
    ),
]


def normalize_letter_grade(letter_grade: str) -> str:
    """Normalisasi dan validasi nilai huruf (A, B, C, D, atau E)."""
    if not isinstance(letter_grade, str):
        raise ValueError("Nilai huruf harus berupa teks (A, B, C, D, atau E).")
    normalized = letter_grade.strip().upper()
    if normalized not in GRADE_SCALE:
        allowed = ", ".join(VALID_LETTER_GRADES)
        raise ValueError(
            f"Nilai huruf '{letter_grade}' tidak valid. Pilihan yang diperbolehkan: {allowed}."
        )
    return normalized


def letter_to_numeric(letter_grade: str) -> float:
    """Konversi nilai huruf ke nilai angka sesuai skala akademik."""
    normalized = normalize_letter_grade(letter_grade)
    return GRADE_SCALE[normalized]


def is_passing_numeric(numeric_grade: float) -> bool:
    """Periksa apakah nilai angka memenuhi batas kelulusan (>= 2.0 / minimal D)."""
    return float(numeric_grade) >= MIN_PASSING_NUMERIC


def is_passing_letter(letter_grade: str) -> bool:
    """Periksa apakah nilai huruf lulus (minimal D / >= 2.0)."""
    return is_passing_numeric(letter_to_numeric(letter_grade))


def validate_attendance(attendance_pct: float) -> float:
    """Validasi presensi mahasiswa: wajib >= 75% dan <= 100%."""
    try:
        value = float(attendance_pct)
    except (TypeError, ValueError) as exc:
        raise ValueError("Persentase presensi harus berupa angka yang valid.") from exc

    if value < 0.0 or value > MAX_ATTENDANCE_PCT:
        raise ValueError("Persentase presensi harus berada di antara 0% sampai 100%.")
    if value < MIN_ATTENDANCE_PCT:
        raise ValueError(
            f"Nilai tidak dapat diinput: presensi mahasiswa ({value:.1f}%) "
            f"kurang dari syarat minimal {MIN_ATTENDANCE_PCT:.0f}%."
        )
    return round(value, 2)


def get_graduation_predicate(ipk: float, total_sks: int = 1) -> str:
    """Tentukan predikat kelulusan berdasarkan IPK dan total SKS lulus."""
    if total_sks <= 0:
        return "Belum Ada Nilai"
    for rule in GRADUATION_PREDICATES:
        if ipk >= rule.min_ipk:
            return rule.label
    return "Perlu Perbaikan"


def get_predicate_badge(ipk: float, total_sks: int = 1) -> str:
    """Kembalikan nama warna badge UI untuk predikat."""
    if total_sks <= 0:
        return "slate"
    for rule in GRADUATION_PREDICATES:
        if ipk >= rule.min_ipk:
            return rule.badge
    return "rose"


def get_academic_rules_summary() -> dict:
    """Kembalikan ringkasan konfigurasi aturan akademik untuk API & antarmuka."""
    return {
        "grade_scale": [
            {
                "letter": letter,
                "numeric": GRADE_SCALE[letter],
                "is_passing": is_passing_numeric(GRADE_SCALE[letter]),
                "description": GRADE_DESCRIPTIONS[letter],
            }
            for letter in VALID_LETTER_GRADES
        ],
        "min_passing_letter": MIN_PASSING_LETTER,
        "min_passing_numeric": MIN_PASSING_NUMERIC,
        "min_attendance_pct": MIN_ATTENDANCE_PCT,
        "predicates": [
            {
                "min_ipk": rule.min_ipk,
                "label": rule.label,
                "badge": rule.badge,
                "description": rule.description,
            }
            for rule in GRADUATION_PREDICATES
        ],
    }
