"""Skrip peluncuran server development untuk Modul Nilai & Transkrip Akademik."""

from __future__ import annotations

import uvicorn


def main() -> None:
    print("=" * 64)
    print("  SIAKAD — Modul Nilai & Transkrip Akademik (Tugas Minggu 9)")
    print("  Buka aplikasi di browser : http://127.0.0.1:8000")
    print("  Dokumentasi API (Swagger): http://127.0.0.1:8000/docs")
    print("=" * 64)
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
