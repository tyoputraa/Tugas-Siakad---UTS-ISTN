"""Skrip inisialisasi database (jalankan migrasi Alembic + seed data demo)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from alembic import command
from alembic.config import Config

from app.database import SessionLocal
from app.seed import seed_demo_data


def initialize_database() -> dict[str, int]:
    alembic_cfg = Config(str(ROOT_DIR / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")

    with SessionLocal() as db:
        result = seed_demo_data(db)
    return result


if __name__ == "__main__":
    summary = initialize_database()
    print(f"Inisialisasi database selesai: {summary}")
