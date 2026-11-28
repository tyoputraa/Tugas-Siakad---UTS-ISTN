from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.calon_mahasiswa import CalonMahasiswa


def generate_nim(tahun: int, kode_prodi: str, db: Session) -> str:
    """
    Menghasilkan NIM otomatis dengan format: YYYYKKK-NNNN.
    Contoh: 2025001-0001.

    Fungsi ini harus dipanggil di dalam transaksi database yang terkunci
    (misalnya BEGIN IMMEDIATE pada SQLite) agar aman dari race condition.
    """
    if tahun < 2000 or tahun > 2100:
        raise ValueError("Tahun penerimaan harus berada di antara 2000 dan 2100.")
    if len(kode_prodi) != 3:
        raise ValueError("Kode program studi harus tepat 3 karakter.")

    prefix = f"{tahun:04d}{kode_prodi}-"
    existing_nims = db.scalars(
        select(CalonMahasiswa.nim).where(CalonMahasiswa.nim.like(f"{prefix}%"))
    ).all()

    max_sequence = 0
    for nim in existing_nims:
        if not nim:
            continue
        parts = nim.split("-")
        if len(parts) == 2 and parts[1].isdigit():
            max_sequence = max(max_sequence, int(parts[1]))

    next_sequence = max_sequence + 1
    if next_sequence > 9999:
        raise ValueError("Nomor urut NIM untuk tahun dan prodi ini sudah penuh (maksimal 9999).")

    return f"{prefix}{next_sequence:04d}"
