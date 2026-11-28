"""add nim column to calon_mahasiswa

Revision ID: 20261119_0002
Revises: 20261119_0001
Create Date: 2026-11-19 13:38:00

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261119_0002"
down_revision: str | Sequence[str] | None = "20261119_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("calon_mahasiswa", schema=None) as batch_op:
        batch_op.add_column(sa.Column("nim", sa.String(length=12), nullable=True))
        batch_op.create_index("ix_calon_mahasiswa_nim", ["nim"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("calon_mahasiswa", schema=None) as batch_op:
        batch_op.drop_index("ix_calon_mahasiswa_nim")
        batch_op.drop_column("nim")
