"""Minggu 10: upgrade audit trigger (termasuk presensi) & tambah immutability trigger pada grade_history.

Revision ID: 0002_minggu10_audit_triggers
Revises: 0001_initial_schema
Create Date: 2026-11-25 14:55:00
"""

from __future__ import annotations

from alembic import op

from app.db.database import (
    TRIGGER_AUDIT_PREVENT_UPDATE_SQL,
    TRIGGER_GRADE_UPDATE_SQL,
)

revision = "0002_minggu10_audit_triggers"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_grades_after_update;")
    op.execute(TRIGGER_GRADE_UPDATE_SQL)
    op.execute(TRIGGER_AUDIT_PREVENT_UPDATE_SQL)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_grade_history_prevent_update;")
    op.execute("DROP TRIGGER IF EXISTS trg_grades_after_update;")
    op.execute(
        """
        CREATE TRIGGER IF NOT EXISTS trg_grades_after_update
        AFTER UPDATE OF letter_grade, numeric_grade ON grades
        WHEN OLD.letter_grade != NEW.letter_grade OR OLD.numeric_grade != NEW.numeric_grade
        BEGIN
            INSERT INTO grade_history (
                grade_id, old_value, new_value, changed_by, changed_at, reason
            ) VALUES (
                NEW.id,
                OLD.letter_grade || ' (' || printf('%.2f', OLD.numeric_grade) || ')',
                NEW.letter_grade || ' (' || printf('%.2f', NEW.numeric_grade) || ')',
                COALESCE(NULLIF(TRIM(NEW.last_changed_by), ''), NEW.input_by, 'Sistem'),
                datetime('now', 'localtime'),
                COALESCE(NULLIF(TRIM(NEW.last_change_reason), ''), 'Perubahan nilai')
            );
        END;
        """
    )
