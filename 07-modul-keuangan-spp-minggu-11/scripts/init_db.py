"""Skrip inisialisasi/reset database dan seeding data demo SPP."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.database import Base, SessionLocal, engine
from app.models import entities  # noqa: F401
from app.seed import seed_demo_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Inisialisasi database & data demo Modul Keuangan SPP")
    parser.add_argument("--reset", action="store_true", help="Drop seluruh tabel dan buat ulang dari awal")
    args = parser.parse_args()

    if args.reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        result = seed_demo_data(db, force=args.reset)
        print(f"Inisialisasi database selesai: {result}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
