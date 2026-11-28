"""Konfigurasi aplikasi berbasis environment variable."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)


class Settings(BaseSettings):
    """Pengaturan aplikasi yang dibaca dari environment variable / file .env."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = Field(default="Sistem Presensi Mahasiswa QR Code", alias="APP_NAME")
    app_host: str = Field(default="127.0.0.1", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    app_timezone: str = Field(default="Asia/Jakarta", alias="APP_TIMEZONE")

    # Wajib dari environment variable; tidak boleh hardcoded di source code.
    secret_key: str = Field(..., alias="SECRET_KEY", min_length=16)
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")

    database_url: str = Field(default="sqlite:///./presensi_qr.db", alias="DATABASE_URL")

    qr_default_valid_minutes: int = Field(default=15, alias="QR_DEFAULT_VALID_MINUTES", ge=1, le=60)
    attendance_present_window_minutes: int = Field(
        default=15, alias="ATTENDANCE_PRESENT_WINDOW_MINUTES", ge=1, le=60
    )
    attendance_late_window_minutes: int = Field(
        default=30, alias="ATTENDANCE_LATE_WINDOW_MINUTES", ge=1, le=120
    )
    attendance_min_percentage: float = Field(
        default=75.0, alias="ATTENDANCE_MIN_PERCENTAGE", ge=0.0, le=100.0
    )

    rate_limit_max_requests: int = Field(default=15, alias="RATE_LIMIT_MAX_REQUESTS", ge=1)
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS", ge=1)

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.0-flash", alias="GEMINI_MODEL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        if value.upper() != "HS256":
            raise ValueError("JWT_ALGORITHM harus menggunakan HS256.")
        return "HS256"

    @field_validator("attendance_late_window_minutes")
    @classmethod
    def validate_windows(cls, value: int, info) -> int:
        present = info.data.get("attendance_present_window_minutes", 15)
        if value < present:
            raise ValueError("ATTENDANCE_LATE_WINDOW_MINUTES harus >= ATTENDANCE_PRESENT_WINDOW_MINUTES.")
        return value

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Mengembalikan instance konfigurasi singleton."""
    return Settings()
