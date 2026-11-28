"""Konfigurasi koneksi database SQLAlchemy, SQLite PRAGMA, Trigger, dan View."""

from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Base class untuk semua model ORM SQLAlchemy."""


TRIGGER_GRADE_UPDATE_SQL = """
CREATE TRIGGER IF NOT EXISTS trg_grades_after_update
AFTER UPDATE OF letter_grade, numeric_grade, attendance_pct ON grades
WHEN OLD.letter_grade != NEW.letter_grade
  OR OLD.numeric_grade != NEW.numeric_grade
  OR OLD.attendance_pct != NEW.attendance_pct
BEGIN
    INSERT INTO grade_history (
        grade_id,
        old_value,
        new_value,
        changed_by,
        changed_at,
        reason
    ) VALUES (
        NEW.id,
        CASE
            WHEN OLD.letter_grade != NEW.letter_grade OR OLD.numeric_grade != NEW.numeric_grade
                THEN OLD.letter_grade || ' (' || printf('%.2f', OLD.numeric_grade) || ')'
            ELSE OLD.letter_grade || ' (Presensi ' || printf('%.1f', OLD.attendance_pct) || '%)'
        END,
        CASE
            WHEN OLD.letter_grade != NEW.letter_grade OR OLD.numeric_grade != NEW.numeric_grade
                THEN NEW.letter_grade || ' (' || printf('%.2f', NEW.numeric_grade) || ')'
            ELSE NEW.letter_grade || ' (Presensi ' || printf('%.1f', NEW.attendance_pct) || '%)'
        END,
        COALESCE(NULLIF(TRIM(NEW.last_changed_by), ''), NEW.input_by, 'Sistem'),
        datetime('now', 'localtime'),
        COALESCE(NULLIF(TRIM(NEW.last_change_reason), ''), 'Perubahan nilai')
    );
END;
"""

TRIGGER_AUDIT_PREVENT_UPDATE_SQL = """
CREATE TRIGGER IF NOT EXISTS trg_grade_history_prevent_update
BEFORE UPDATE ON grade_history
BEGIN
    SELECT RAISE(ABORT, 'Audit trail grade_history bersifat permanen dan tidak dapat diubah.');
END;
"""

VIEW_STUDENT_GRADE_HISTORY_SQL = """
CREATE VIEW IF NOT EXISTS v_student_grade_history AS
SELECT
    gh.id AS id,
    gh.grade_id AS grade_id,
    s.id AS student_id,
    s.nim AS nim,
    s.name AS student_name,
    s.program_studi AS program_studi,
    c.id AS course_id,
    c.code AS course_code,
    c.name AS course_name,
    c.sks AS sks,
    sem.id AS semester_id,
    sem.code AS semester_code,
    sem.name AS semester_name,
    gh.old_value AS old_value,
    gh.new_value AS new_value,
    gh.changed_by AS changed_by,
    gh.changed_at AS changed_at,
    gh.reason AS reason
FROM grade_history gh
INNER JOIN grades g ON g.id = gh.grade_id
INNER JOIN students s ON s.id = g.student_id
INNER JOIN courses c ON c.id = g.course_id
INNER JOIN semesters sem ON sem.id = g.semester_id;
"""


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    """Aktifkan foreign key constraint & WAL mode setiap koneksi SQLite dibuka."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA journal_mode=WAL;")
    finally:
        cursor.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    """Buat SQLAlchemy engine dengan konfigurasi optimal untuk SQLite."""
    url = database_url or settings.DATABASE_URL
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    eng = create_engine(url, connect_args=connect_args, future=True)
    if url.startswith("sqlite"):
        event.listen(eng, "connect", _configure_sqlite_pragmas)
    return eng


engine: Engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def ensure_database_objects(target_engine: Engine | None = None) -> None:
    """Pastikan trigger audit trail, proteksi immutability, dan view tersedia di database."""
    eng = target_engine or engine
    with eng.begin() as conn:
        if eng.dialect.name == "sqlite":
            conn.execute(text("DROP TRIGGER IF EXISTS trg_grades_after_update;"))
            conn.execute(text(TRIGGER_GRADE_UPDATE_SQL))
            conn.execute(text(TRIGGER_AUDIT_PREVENT_UPDATE_SQL))
            conn.execute(text(VIEW_STUDENT_GRADE_HISTORY_SQL))


def init_db(target_engine: Engine | None = None) -> None:
    """Buat seluruh tabel, trigger, dan view (digunakan untuk inisialisasi / pengujian)."""
    from app.db import models  # noqa: F401

    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    ensure_database_objects(eng)


def get_db() -> Generator[Session, None, None]:
    """Dependency FastAPI untuk menyediakan sesi database per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
