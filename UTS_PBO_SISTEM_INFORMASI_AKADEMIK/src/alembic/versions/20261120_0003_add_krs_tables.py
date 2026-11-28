"""add krs tables

Revision ID: 20261120_0003
Revises: 20261119_0002
Create Date: 2026-11-20 11:00:00

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261120_0003"
down_revision: str | Sequence[str] | None = "20261119_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "skala_nilai",
        sa.Column("huruf", sa.String(length=2), nullable=False),
        sa.Column("bobot", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("keterangan", sa.String(length=50), nullable=False),
        sa.CheckConstraint("bobot >= 0.0 AND bobot <= 4.0", name="ck_skala_nilai_bobot_range"),
        sa.PrimaryKeyConstraint("huruf"),
    )

    op.create_table(
        "matakuliah",
        sa.Column("kode_mk", sa.String(length=10), nullable=False),
        sa.Column("nama_mk", sa.String(length=120), nullable=False),
        sa.Column("sks", sa.Integer(), nullable=False),
        sa.Column("semester_paket", sa.Integer(), nullable=False),
        sa.Column("hari", sa.String(length=10), nullable=False),
        sa.Column("jam_mulai", sa.Time(), nullable=False),
        sa.Column("jam_selesai", sa.Time(), nullable=False),
        sa.Column("kuota", sa.Integer(), nullable=False),
        sa.CheckConstraint("sks >= 1 AND sks <= 6", name="ck_matakuliah_sks_range"),
        sa.CheckConstraint(
            "hari IN ('Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu')",
            name="ck_matakuliah_hari_valid",
        ),
        sa.CheckConstraint("jam_mulai < jam_selesai", name="ck_matakuliah_jam_valid"),
        sa.PrimaryKeyConstraint("kode_mk"),
    )

    op.create_table(
        "prerequisite",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kode_mk", sa.String(length=10), nullable=False),
        sa.Column("prasyarat_kode_mk", sa.String(length=10), nullable=False),
        sa.Column("min_nilai", sa.String(length=2), nullable=False),
        sa.CheckConstraint("kode_mk <> prasyarat_kode_mk", name="ck_prerequisite_not_self"),
        sa.ForeignKeyConstraint(["kode_mk"], ["matakuliah.kode_mk"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["min_nilai"], ["skala_nilai.huruf"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["prasyarat_kode_mk"], ["matakuliah.kode_mk"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kode_mk", "prasyarat_kode_mk", name="uq_prerequisite_pair"),
    )
    op.create_index("ix_prerequisite_kode_mk", "prerequisite", ["kode_mk"], unique=False)
    op.create_index(
        "ix_prerequisite_prasyarat_kode_mk", "prerequisite", ["prasyarat_kode_mk"], unique=False
    )

    op.create_table(
        "krs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("nim", sa.String(length=12), nullable=False),
        sa.Column("semester", sa.Integer(), nullable=False),
        sa.Column("tahun_akademik", sa.String(length=9), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("dosen_pa_id", sa.String(length=30), nullable=True),
        sa.Column("catatan_revisi", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("semester >= 1 AND semester <= 14", name="ck_krs_semester_range"),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'REVISION')",
            name="ck_krs_status_valid",
        ),
        sa.ForeignKeyConstraint(["nim"], ["calon_mahasiswa.nim"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nim", "semester", "tahun_akademik", name="uq_krs_nim_semester_ta"),
    )
    op.create_index("ix_krs_nim", "krs", ["nim"], unique=False)
    op.create_index("ix_krs_nim_semester", "krs", ["nim", "semester"], unique=False)
    op.create_index("ix_krs_status", "krs", ["status"], unique=False)

    op.create_table(
        "krs_detail",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("krs_id", sa.Integer(), nullable=False),
        sa.Column("kode_mk", sa.String(length=10), nullable=False),
        sa.Column("nilai_huruf", sa.String(length=2), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["kode_mk"], ["matakuliah.kode_mk"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["krs_id"], ["krs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["nilai_huruf"], ["skala_nilai.huruf"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("krs_id", "kode_mk", name="uq_krs_detail_krs_mk"),
    )
    op.create_index("ix_krs_detail_kode_mk_nilai", "krs_detail", ["kode_mk", "nilai_huruf"], unique=False)
    op.create_index("ix_krs_detail_krs_id_kode_mk", "krs_detail", ["krs_id", "kode_mk"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_krs_detail_krs_id_kode_mk", table_name="krs_detail")
    op.drop_index("ix_krs_detail_kode_mk_nilai", table_name="krs_detail")
    op.drop_table("krs_detail")

    op.drop_index("ix_krs_status", table_name="krs")
    op.drop_index("ix_krs_nim_semester", table_name="krs")
    op.drop_index("ix_krs_nim", table_name="krs")
    op.drop_table("krs")

    op.drop_index("ix_prerequisite_prasyarat_kode_mk", table_name="prerequisite")
    op.drop_index("ix_prerequisite_kode_mk", table_name="prerequisite")
    op.drop_table("prerequisite")

    op.drop_table("matakuliah")
    op.drop_table("skala_nilai")
