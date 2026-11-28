import re
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

INDONESIA_PHONE_REGEX = re.compile(r"^(?:\+62|62|0)8[1-9][0-9]{7,11}$")


class PmbRegisterRequest(BaseModel):
    nama_lengkap: str = Field(..., min_length=2, max_length=150, examples=["Budi Santoso"])
    email: EmailStr = Field(..., examples=["budi.santoso@example.com"])
    phone: str = Field(..., min_length=10, max_length=20, examples=["081234567890"])
    tanggal_lahir: date = Field(..., examples=["2006-05-14"])
    alamat: str = Field(..., min_length=5, examples=["Jl. Merdeka No. 10, Jakarta"])
    program_studi_id: int = Field(..., gt=0, examples=[1])
    jalur_masuk_id: int = Field(..., gt=0, examples=[1])

    @field_validator("nama_lengkap", "alamat")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field tidak boleh kosong atau hanya berisi spasi.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("phone")
    @classmethod
    def validate_indonesian_phone(cls, value: str) -> str:
        cleaned = value.strip().replace(" ", "").replace("-", "")
        if not INDONESIA_PHONE_REGEX.match(cleaned):
            raise ValueError(
                "Nomor telepon harus menggunakan format Indonesia yang valid "
                "(contoh: 081234567890, +6281234567890, atau 6281234567890)."
            )
        return cleaned

    @field_validator("tanggal_lahir")
    @classmethod
    def validate_birth_date(cls, value: date) -> date:
        if value >= date.today():
            raise ValueError("Tanggal lahir harus berada di masa lalu.")
        return value


class ProgramStudiInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kode: str
    nama: str
    fakultas: str


class JalurMasukInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kode: str
    nama: str


class PmbRegisterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nama_lengkap: str
    email: str
    phone: str
    tanggal_lahir: date
    alamat: str
    program_studi_id: int
    jalur_masuk_id: int
    status: str
    nim: str | None = None
    created_at: datetime
    approved_at: datetime | None = None
    program_studi: ProgramStudiInfo | None = None
    jalur_masuk: JalurMasukInfo | None = None


class PmbApproveRequest(BaseModel):
    tahun: int | None = Field(default=None, ge=2000, le=2100, examples=[2025])


class PmbApproveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nama_lengkap: str
    email: str
    status: str
    nim: str
    approved_at: datetime
    program_studi: ProgramStudiInfo
    jalur_masuk: JalurMasukInfo


class PmbStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nama_lengkap: str
    email: str
    phone: str
    status: str
    nim: str | None = None
    created_at: datetime
    approved_at: datetime | None = None
    program_studi: ProgramStudiInfo
    jalur_masuk: JalurMasukInfo


class ProdiStatsItem(BaseModel):
    program_studi_id: int
    kode: str
    nama: str
    jumlah: int


class JalurStatsItem(BaseModel):
    jalur_masuk_id: int
    kode: str
    nama: str
    jumlah: int


class PmbStatsResponse(BaseModel):
    total_pendaftar: int
    pending: int
    approved: int
    rejected: int
    per_program_studi: list[ProdiStatsItem]
    per_jalur_masuk: list[JalurStatsItem]
