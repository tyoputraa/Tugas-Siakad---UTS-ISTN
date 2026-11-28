from datetime import UTC, datetime, time
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class KRSStatus(str, Enum):
    """State Machine status pengisian KRS mahasiswa."""

    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REVISION = "REVISION"


class SkalaNilai(Base):
    """Tabel referensi konversi huruf mutu ke bobot numerik."""

    __tablename__ = "skala_nilai"
    __table_args__ = (
        CheckConstraint("bobot >= 0.0 AND bobot <= 4.0", name="ck_skala_nilai_bobot_range"),
    )

    huruf: Mapped[str] = mapped_column(String(2), primary_key=True)
    bobot: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False)
    keterangan: Mapped[str] = mapped_column(String(50), nullable=False)


class MataKuliah(Base):
    """Tabel master katalog mata kuliah beserta jadwal perkuliahan."""

    __tablename__ = "matakuliah"
    __table_args__ = (
        CheckConstraint("sks >= 1 AND sks <= 6", name="ck_matakuliah_sks_range"),
        CheckConstraint(
            "hari IN ('Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu')",
            name="ck_matakuliah_hari_valid",
        ),
        CheckConstraint("jam_mulai < jam_selesai", name="ck_matakuliah_jam_valid"),
    )

    kode_mk: Mapped[str] = mapped_column(String(10), primary_key=True)
    nama_mk: Mapped[str] = mapped_column(String(120), nullable=False)
    sks: Mapped[int] = mapped_column(Integer, nullable=False)
    semester_paket: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    hari: Mapped[str] = mapped_column(String(10), nullable=False)
    jam_mulai: Mapped[time] = mapped_column(Time, nullable=False)
    jam_selesai: Mapped[time] = mapped_column(Time, nullable=False)
    kuota: Mapped[int] = mapped_column(Integer, nullable=False, default=40)

    krs_details: Mapped[list["KRSDetail"]] = relationship(
        "KRSDetail",
        back_populates="matakuliah",
    )
    prerequisites: Mapped[list["Prerequisite"]] = relationship(
        "Prerequisite",
        foreign_keys="Prerequisite.kode_mk",
        back_populates="matakuliah",
        cascade="all, delete-orphan",
    )
    required_for: Mapped[list["Prerequisite"]] = relationship(
        "Prerequisite",
        foreign_keys="Prerequisite.prasyarat_kode_mk",
        back_populates="prasyarat_matakuliah",
    )


class Prerequisite(Base):
    """Tabel relasi prasyarat antar mata kuliah."""

    __tablename__ = "prerequisite"
    __table_args__ = (
        UniqueConstraint("kode_mk", "prasyarat_kode_mk", name="uq_prerequisite_pair"),
        CheckConstraint("kode_mk <> prasyarat_kode_mk", name="ck_prerequisite_not_self"),
        Index("ix_prerequisite_kode_mk", "kode_mk"),
        Index("ix_prerequisite_prasyarat_kode_mk", "prasyarat_kode_mk"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kode_mk: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("matakuliah.kode_mk", ondelete="CASCADE"),
        nullable=False,
    )
    prasyarat_kode_mk: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("matakuliah.kode_mk", ondelete="RESTRICT"),
        nullable=False,
    )
    min_nilai: Mapped[str] = mapped_column(
        String(2),
        ForeignKey("skala_nilai.huruf", ondelete="RESTRICT"),
        nullable=False,
        default="C",
    )

    matakuliah: Mapped["MataKuliah"] = relationship(
        "MataKuliah",
        foreign_keys=[kode_mk],
        back_populates="prerequisites",
    )
    prasyarat_matakuliah: Mapped["MataKuliah"] = relationship(
        "MataKuliah",
        foreign_keys=[prasyarat_kode_mk],
        back_populates="required_for",
    )


class KRS(Base):
    """Header Kartu Rencana Studi mahasiswa per semester."""

    __tablename__ = "krs"
    __table_args__ = (
        UniqueConstraint("nim", "semester", "tahun_akademik", name="uq_krs_nim_semester_ta"),
        CheckConstraint(
            "status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'REVISION')",
            name="ck_krs_status_valid",
        ),
        CheckConstraint("semester >= 1 AND semester <= 14", name="ck_krs_semester_range"),
        Index("ix_krs_nim_semester", "nim", "semester"),
        Index("ix_krs_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nim: Mapped[str] = mapped_column(
        String(12),
        ForeignKey("calon_mahasiswa.nim", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    tahun_akademik: Mapped[str] = mapped_column(String(9), nullable=False, default="2026/2027")
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=KRSStatus.DRAFT.value,
    )
    dosen_pa_id: Mapped[str | None] = mapped_column(String(30), nullable=True)
    catatan_revisi: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    mahasiswa: Mapped["CalonMahasiswa"] = relationship(  # type: ignore[name-defined]
        "CalonMahasiswa",
        primaryjoin="KRS.nim == foreign(CalonMahasiswa.nim)",
        viewonly=True,
    )
    details: Mapped[list["KRSDetail"]] = relationship(
        "KRSDetail",
        back_populates="krs",
        cascade="all, delete-orphan",
    )


class KRSDetail(Base):
    """Detail mata kuliah yang diambil pada sebuah KRS (serta nilai jika sudah lulus)."""

    __tablename__ = "krs_detail"
    __table_args__ = (
        UniqueConstraint("krs_id", "kode_mk", name="uq_krs_detail_krs_mk"),
        Index("ix_krs_detail_krs_id_kode_mk", "krs_id", "kode_mk"),
        Index("ix_krs_detail_kode_mk_nilai", "kode_mk", "nilai_huruf"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    krs_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("krs.id", ondelete="CASCADE"),
        nullable=False,
    )
    kode_mk: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("matakuliah.kode_mk", ondelete="RESTRICT"),
        nullable=False,
    )
    nilai_huruf: Mapped[str | None] = mapped_column(
        String(2),
        ForeignKey("skala_nilai.huruf", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    krs: Mapped["KRS"] = relationship("KRS", back_populates="details")
    matakuliah: Mapped["MataKuliah"] = relationship("MataKuliah", back_populates="krs_details")
