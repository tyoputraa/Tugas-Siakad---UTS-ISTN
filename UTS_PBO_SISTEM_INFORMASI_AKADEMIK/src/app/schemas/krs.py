from datetime import datetime, time

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AddCourseRequest(BaseModel):
    kode_mk: str = Field(..., min_length=2, max_length=10, examples=["IF201"])
    semester: int = Field(default=2, ge=1, le=14, examples=[2])
    tahun_akademik: str = Field(default="2026/2027", min_length=9, max_length=9, examples=["2026/2027"])

    @field_validator("kode_mk")
    @classmethod
    def normalize_kode_mk(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("Kode mata kuliah tidak boleh kosong.")
        return cleaned


class ApproveKRSRequest(BaseModel):
    dosen_pa_id: str = Field(..., min_length=2, max_length=30, examples=["DSN-001"])
    semester: int = Field(default=2, ge=1, le=14, examples=[2])
    tahun_akademik: str = Field(default="2026/2027", min_length=9, max_length=9, examples=["2026/2027"])

    @field_validator("dosen_pa_id")
    @classmethod
    def normalize_dosen_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("ID Dosen PA tidak boleh kosong.")
        return cleaned


class RevisionKRSRequest(BaseModel):
    dosen_pa_id: str = Field(..., min_length=2, max_length=30, examples=["DSN-001"])
    catatan_revisi: str | None = Field(
        default="Mohon perbaiki komposisi mata kuliah sesuai arahan PA.",
        examples=["Silakan ganti mata kuliah pilihan dengan MK wajib."],
    )
    semester: int = Field(default=2, ge=1, le=14, examples=[2])
    tahun_akademik: str = Field(default="2026/2027", min_length=9, max_length=9, examples=["2026/2027"])


class MataKuliahInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kode_mk: str
    nama_mk: str
    sks: int
    semester_paket: int
    hari: str
    jam_mulai: time
    jam_selesai: time


class KRSDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kode_mk: str
    nilai_huruf: str | None = None
    matakuliah: MataKuliahInfo


class KRSResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nim: str
    semester: int
    tahun_akademik: str
    status: str
    dosen_pa_id: str | None = None
    catatan_revisi: str | None = None
    total_sks: int
    created_at: datetime
    updated_at: datetime
    details: list[KRSDetailResponse]


class KRSValidationResponse(BaseModel):
    nim: str
    semester: int
    tahun_akademik: str
    valid: bool
    message: str
    failed_validator: str | None = None
