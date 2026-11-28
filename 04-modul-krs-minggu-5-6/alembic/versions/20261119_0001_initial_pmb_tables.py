"""initial pmb tables

Revision ID: 20261119_0001
Revises:
Create Date: 2026-11-19 13:05:00

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261119_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "program_studi",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kode", sa.String(length=3), nullable=False),
        sa.Column("nama", sa.String(length=100), nullable=False),
        sa.Column("fakultas", sa.String(length=100), nullable=False),
        sa.CheckConstraint("length(kode) = 3", name="ck_program_studi_kode_length"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kode"),
    )
    op.create_index("ix_program_studi_kode", "program_studi", ["kode"], unique=True)

    op.create_table(
        "jalur_masuk",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kode", sa.String(length=20), nullable=False),
        sa.Column("nama", sa.String(length=100), nullable=False),
        sa.Column("deskripsi", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kode"),
    )
    op.create_index("ix_jalur_masuk_kode", "jalur_masuk", ["kode"], unique=True)

    op.create_table(
        "calon_mahasiswa",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nama_lengkap", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("tanggal_lahir", sa.Date(), nullable=False),
        sa.Column("alamat", sa.Text(), nullable=False),
        sa.Column("program_studi_id", sa.Integer(), nullable=False),
        sa.Column("jalur_masuk_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_calon_mahasiswa_status",
        ),
        sa.CheckConstraint(
            "phone GLOB '08*' OR phone GLOB '+628*' OR phone GLOB '628*'",
            name="ck_calon_mahasiswa_phone_id",
        ),
        sa.ForeignKeyConstraint(
            ["jalur_masuk_id"],
            ["jalur_masuk.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["program_studi_id"],
            ["program_studi.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_calon_mahasiswa_email", "calon_mahasiswa", ["email"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_calon_mahasiswa_email", table_name="calon_mahasiswa")
    op.drop_table("calon_mahasiswa")

    op.drop_index("ix_jalur_masuk_kode", table_name="jalur_masuk")
    op.drop_table("jalur_masuk")

    op.drop_index("ix_program_studi_kode", table_name="program_studi")
    op.drop_table("program_studi")
