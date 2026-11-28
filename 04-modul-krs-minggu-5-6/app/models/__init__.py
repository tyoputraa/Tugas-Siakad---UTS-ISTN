from app.models.calon_mahasiswa import CalonMahasiswa, StatusPendaftaran
from app.models.jalur_masuk import JalurMasuk
from app.models.krs import KRS, KRSDetail, KRSStatus, MataKuliah, Prerequisite, SkalaNilai
from app.models.program_studi import ProgramStudi

__all__ = [
    "CalonMahasiswa",
    "JalurMasuk",
    "KRS",
    "KRSDetail",
    "KRSStatus",
    "MataKuliah",
    "Prerequisite",
    "ProgramStudi",
    "SkalaNilai",
    "StatusPendaftaran",
]
