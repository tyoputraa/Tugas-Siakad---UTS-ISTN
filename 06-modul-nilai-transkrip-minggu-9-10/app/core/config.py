"""Konfigurasi aplikasi dan metadata institusi untuk transkrip akademik."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    """Pengaturan utama aplikasi."""

    APP_NAME: str = os.getenv("APP_NAME", "SIAKAD — Modul Nilai & Transkrip Akademik")
    APP_VERSION: str = "1.0.0"
    SECRET_KEY: str = os.getenv(
        "SECRET_KEY", "siakad-minggu9-nilai-transkrip-secret-key-2026"
    )
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'akademik.db').as_posix()}"
    )

    # Identitas institusi untuk header & footer PDF Transkrip Akademik
    UNIVERSITY_NAME: str = os.getenv(
        "UNIVERSITY_NAME", "UNIVERSITAS TEKNOLOGI NUSANTARA"
    )
    FACULTY_NAME: str = os.getenv(
        "FACULTY_NAME", "FAKULTAS TEKNIK DAN ILMU KOMPUTER"
    )
    UNIVERSITY_ADDRESS: str = os.getenv(
        "UNIVERSITY_ADDRESS",
        "Jl. Pendidikan Raya No. 45, Jakarta Selatan 12640 • Telp. (021) 7890-1234 • www.utn.ac.id",
    )
    UNIVERSITY_CITY: str = os.getenv("UNIVERSITY_CITY", "Jakarta")
    DEAN_NAME: str = os.getenv("DEAN_NAME", "Prof. Dr. Ir. Ahmad Fauzi, M.T.")
    DEAN_NIP: str = os.getenv("DEAN_NIP", "196805141994031002")
    DEAN_TITLE: str = os.getenv("DEAN_TITLE", "Dekan Fakultas Teknik dan Ilmu Komputer")

    STATIC_DIR: Path = BASE_DIR / "app" / "static"
    TEMPLATES_DIR: Path = BASE_DIR / "app" / "templates"
    UNIVERSITY_LOGO_PNG: Path = STATIC_DIR / "img" / "logo_universitas.png"
    UNIVERSITY_LOGO_SVG: Path = STATIC_DIR / "img" / "logo_universitas.svg"
    DEAN_SIGNATURE_PNG: Path = STATIC_DIR / "img" / "ttd_dekan.png"
    DEAN_SIGNATURE_SVG: Path = STATIC_DIR / "img" / "ttd_dekan.svg"


settings = Settings()
