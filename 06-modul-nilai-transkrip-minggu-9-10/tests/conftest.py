"""Fixture pytest dengan database SQLite terisolasi (lengkap dengan trigger & view)."""

from __future__ import annotations

from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import create_db_engine, get_db, init_db
from app.db.models import Course, Semester, Student
from app.db.seed import seed_database
from app.main import app


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Buat database SQLite baru per test lengkap dengan tabel, trigger, dan view."""
    db_file = tmp_path / "test_akademik.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(test_engine)

    TestingSession = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


@pytest.fixture()
def base_catalog(db_session: Session) -> dict:
    """Siapkan semester dan mata kuliah dengan variasi SKS (2, 3, 4) untuk unit test."""
    sem1 = Semester(
        code="20241",
        name="Ganjil 2024/2025",
        academic_year="2024/2025",
        term="Ganjil",
        semester_order=1,
    )
    sem2 = Semester(
        code="20242",
        name="Genap 2024/2025",
        academic_year="2024/2025",
        term="Genap",
        semester_order=2,
    )
    sem3 = Semester(
        code="20251",
        name="Ganjil 2025/2026",
        academic_year="2025/2026",
        term="Ganjil",
        semester_order=3,
        is_active=True,
    )
    db_session.add_all([sem1, sem2, sem3])

    c_alg = Course(code="IF101", name="Algoritma", sks=4, recommended_semester=1)
    c_mat = Course(code="IF102", name="Matematika Diskrit", sks=3, recommended_semester=1)
    c_eng = Course(code="IF103", name="Bahasa Inggris", sks=2, recommended_semester=1)
    c_db = Course(code="IF201", name="Basis Data", sks=3, recommended_semester=2)
    c_os = Course(code="IF202", name="Sistem Operasi", sks=4, recommended_semester=2)
    c_ai = Course(code="IF301", name="Kecerdasan Buatan", sks=3, recommended_semester=3)
    db_session.add_all([c_alg, c_mat, c_eng, c_db, c_os, c_ai])
    db_session.commit()

    return {
        "sem1": sem1,
        "sem2": sem2,
        "sem3": sem3,
        "c_alg": c_alg,  # 4 SKS
        "c_mat": c_mat,  # 3 SKS
        "c_eng": c_eng,  # 2 SKS
        "c_db": c_db,    # 3 SKS
        "c_os": c_os,    # 4 SKS
        "c_ai": c_ai,    # 3 SKS
    }


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """FastAPI TestClient dengan database terisolasi yang sudah di-seed."""
    db_file = tmp_path / "test_api.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(test_engine)

    TestingSession = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    with TestingSession() as seed_db:
        seed_database(seed_db)

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()
