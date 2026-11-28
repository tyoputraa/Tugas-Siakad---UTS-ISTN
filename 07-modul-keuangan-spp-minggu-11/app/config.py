from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Dict

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Konfigurasi terpusat aplikasi berbasis environment variable (.env)."""

    app_name: str = "Sistem Manajemen Pembayaran SPP"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    secret_key: str = "spp-super-secret-session-key-2026"

    database_url: str = f"sqlite:///{(BASE_DIR / 'spp_keuangan.db').as_posix()}"

    webhook_secret: str = "spp-webhook-secret-key-2026"

    default_semester: str = "2026-1"
    default_semester_start: str = "2026-11-01"
    default_due_days: int = 14
    tuition_teknik: int = 5_000_000
    tuition_ekonomi: int = 4_000_000

    # Konfigurasi denda keterlambatan (dapat diubah lewat env atau endpoint/UI pengaturan)
    # Asumsi default: 2% per periode 30 hari keterlambatan dari tagihan pokok, maks 10%
    penalty_mode: str = "percentage_per_month"  # percentage_per_month | fixed_per_month
    penalty_rate_percent: float = 2.0
    penalty_fixed_amount: int = 100_000
    penalty_max_percent: float = 10.0

    scheduler_enabled: bool = True
    reminder_before_due_days: int = 3
    overdue_long_days: int = 60

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "keuangan@kampus.ac.id"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def tuition_by_prodi(self) -> Dict[str, int]:
        return {
            "Teknik": self.tuition_teknik,
            "Ekonomi": self.tuition_ekonomi,
        }

    @property
    def parsed_default_semester_start(self) -> date:
        return date.fromisoformat(self.default_semester_start)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)


@lru_cache
def get_settings() -> Settings:
    return Settings()
