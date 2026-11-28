import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base
from app.models import CalonMahasiswa, StatusPendaftaran
from app.services.nim_generator import generate_nim
from app.services.pmb_service import approve_calon_mahasiswa, seed_reference_data


def _register_applicant(
    client: TestClient,
    email: str,
    prodi_id: int = 1,
    jalur_id: int = 1,
    nama: str = "Calon Mahasiswa",
) -> int:
    response = client.post(
        "/api/pmb/register",
        json={
            "nama_lengkap": nama,
            "email": email,
            "phone": "081234567890",
            "tanggal_lahir": "2006-05-14",
            "alamat": "Jl. Merdeka No. 10, Jakarta",
            "program_studi_id": prodi_id,
            "jalur_masuk_id": jalur_id,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_approve_success(client: TestClient, db_session: Session) -> None:
    calon_id = _register_applicant(client, "approve.ok@example.com")
    response = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2025})
    assert response.status_code == 200

    data = response.json()
    assert data["id"] == calon_id
    assert data["status"] == "approved"
    assert data["nim"] == "2025001-0001"
    assert data["approved_at"] is not None

    saved = db_session.get(CalonMahasiswa, calon_id)
    assert saved is not None
    assert saved.status == StatusPendaftaran.APPROVED.value
    assert saved.nim == "2025001-0001"
    assert saved.approved_at is not None


def test_approve_not_found(client: TestClient) -> None:
    response = client.put("/api/pmb/approve/99999", json={"tahun": 2025})
    assert response.status_code == 404
    assert "tidak ditemukan" in response.json()["detail"].lower()


def test_approve_generate_nim(client: TestClient) -> None:
    calon_id = _register_applicant(client, "gen.nim@example.com", prodi_id=2)
    response = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2025})
    assert response.status_code == 200
    assert response.json()["nim"] == "2025002-0001"


def test_nim_format(client: TestClient) -> None:
    calon_id = _register_applicant(client, "format.nim@example.com", prodi_id=1)
    response = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2025})
    assert response.status_code == 200

    nim = response.json()["nim"]
    assert re.fullmatch(r"^\d{4}[A-Za-z0-9]{3}-\d{4}$", nim) is not None


def test_nim_sequential(client: TestClient) -> None:
    id_1 = _register_applicant(client, "seq1@example.com", prodi_id=1)
    id_2 = _register_applicant(client, "seq2@example.com", prodi_id=1)
    id_3 = _register_applicant(client, "seq3@example.com", prodi_id=1)
    id_prodi2 = _register_applicant(client, "seq4@example.com", prodi_id=2)

    r1 = client.put(f"/api/pmb/approve/{id_1}", json={"tahun": 2025})
    r2 = client.put(f"/api/pmb/approve/{id_2}", json={"tahun": 2025})
    r3 = client.put(f"/api/pmb/approve/{id_3}", json={"tahun": 2025})
    r4 = client.put(f"/api/pmb/approve/{id_prodi2}", json={"tahun": 2025})

    assert r1.json()["nim"] == "2025001-0001"
    assert r2.json()["nim"] == "2025001-0002"
    assert r3.json()["nim"] == "2025001-0003"
    assert r4.json()["nim"] == "2025002-0001"


def test_approve_idempotent(client: TestClient) -> None:
    calon_id = _register_applicant(client, "idempotent@example.com", prodi_id=1)

    first = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2025})
    second = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2025})
    third = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2026})

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 200
    assert first.json()["nim"] == "2025001-0001"
    assert second.json()["nim"] == "2025001-0001"
    assert third.json()["nim"] == "2025001-0001"

    other_id = _register_applicant(client, "after.idempotent@example.com", prodi_id=1)
    other = client.put(f"/api/pmb/approve/{other_id}", json={"tahun": 2025})
    assert other.json()["nim"] == "2025001-0002"


def test_duplicate_nim(db_session: Session) -> None:
    c1 = CalonMahasiswa(
        nama_lengkap="Mahasiswa Satu",
        email="dup1@example.com",
        phone="081234567891",
        tanggal_lahir=date(2006, 1, 10),
        alamat="Jl. Melati No. 1",
        program_studi_id=1,
        jalur_masuk_id=1,
        status=StatusPendaftaran.APPROVED.value,
        nim="2025001-0001",
    )
    c2 = CalonMahasiswa(
        nama_lengkap="Mahasiswa Dua",
        email="dup2@example.com",
        phone="081234567892",
        tanggal_lahir=date(2006, 2, 10),
        alamat="Jl. Melati No. 2",
        program_studi_id=1,
        jalur_masuk_id=1,
        status=StatusPendaftaran.APPROVED.value,
        nim="2025001-0001",
    )
    db_session.add(c1)
    db_session.commit()

    db_session.add(c2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_race_condition(tmp_path) -> None:
    """Menguji eksekusi approve bersamaan pada banyak thread menggunakan SQLite file."""
    db_file = tmp_path / "race_test.db"
    race_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(Engine, "connect")
    def _enable_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
        finally:
            cursor.close()

    Base.metadata.create_all(bind=race_engine)
    RaceSession = sessionmaker(bind=race_engine, autocommit=False, autoflush=False, class_=Session)

    calon_ids: list[int] = []
    with RaceSession() as setup_db:
        seed_reference_data(setup_db)
        for idx in range(6):
            calon = CalonMahasiswa(
                nama_lengkap=f"Peserta Konkuren {idx + 1}",
                email=f"race{idx + 1}@example.com",
                phone="081234567890",
                tanggal_lahir=date(2006, 4, 15),
                alamat="Jl. Kebangsaan No. 1",
                program_studi_id=1,
                jalur_masuk_id=1,
                status=StatusPendaftaran.PENDING.value,
            )
            setup_db.add(calon)
            setup_db.flush()
            calon_ids.append(calon.id)
        setup_db.commit()

    def _approve_worker(target_id: int) -> str:
        with RaceSession() as worker_db:
            result = approve_calon_mahasiswa(db=worker_db, calon_id=target_id, tahun=2025)
            assert result.nim is not None
            return result.nim

    with ThreadPoolExecutor(max_workers=6) as executor:
        generated_nims = list(executor.map(_approve_worker, calon_ids))

    assert len(generated_nims) == 6
    assert len(set(generated_nims)) == 6
    assert sorted(generated_nims) == [
        "2025001-0001",
        "2025001-0002",
        "2025001-0003",
        "2025001-0004",
        "2025001-0005",
        "2025001-0006",
    ]
    race_engine.dispose()


def test_get_status_success(client: TestClient) -> None:
    calon_id = _register_applicant(
        client,
        email="status.ok@example.com",
        prodi_id=1,
        jalur_id=2,
        nama="Rina Kusuma",
    )

    pending_res = client.get(f"/api/pmb/status/{calon_id}")
    assert pending_res.status_code == 200
    pending_data = pending_res.json()
    assert pending_data["nama_lengkap"] == "Rina Kusuma"
    assert pending_data["status"] == "pending"
    assert pending_data["nim"] is None
    assert pending_data["program_studi"]["kode"] == "001"
    assert pending_data["jalur_masuk"]["kode"] == "SNBT"

    client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2025})
    approved_res = client.get(f"/api/pmb/status/{calon_id}")
    assert approved_res.status_code == 200
    approved_data = approved_res.json()
    assert approved_data["status"] == "approved"
    assert approved_data["nim"] == "2025001-0001"
    assert approved_data["approved_at"] is not None


def test_get_status_not_found(client: TestClient) -> None:
    response = client.get("/api/pmb/status/99999")
    assert response.status_code == 404
    assert "tidak ditemukan" in response.json()["detail"].lower()


def test_get_stats(client: TestClient, db_session: Session) -> None:
    id_1 = _register_applicant(client, "stat1@example.com", prodi_id=1, jalur_id=1)
    id_2 = _register_applicant(client, "stat2@example.com", prodi_id=1, jalur_id=2)
    _register_applicant(client, "stat3@example.com", prodi_id=2, jalur_id=3)

    client.put(f"/api/pmb/approve/{id_1}", json={"tahun": 2025})

    rejected_calon = db_session.get(CalonMahasiswa, id_2)
    assert rejected_calon is not None
    rejected_calon.status = StatusPendaftaran.REJECTED.value
    db_session.commit()

    response = client.get("/api/pmb/stats")
    assert response.status_code == 200
    stats = response.json()

    assert stats["total_pendaftar"] == 3
    assert stats["approved"] == 1
    assert stats["rejected"] == 1
    assert stats["pending"] == 1

    prodi_map = {item["kode"]: item["jumlah"] for item in stats["per_program_studi"]}
    jalur_map = {item["kode"]: item["jumlah"] for item in stats["per_jalur_masuk"]}

    assert prodi_map["001"] == 2
    assert prodi_map["002"] == 1
    assert prodi_map["003"] == 0

    assert jalur_map["SNBP"] == 1
    assert jalur_map["SNBT"] == 1
    assert jalur_map["MANDIRI"] == 1


def test_approve_invalid_data(client: TestClient, db_session: Session) -> None:
    calon_id = _register_applicant(client, "rejected.user@example.com")
    calon = db_session.get(CalonMahasiswa, calon_id)
    assert calon is not None
    calon.status = StatusPendaftaran.REJECTED.value
    db_session.commit()

    res_rejected = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 2025})
    assert res_rejected.status_code == 400
    assert "ditolak" in res_rejected.json()["detail"].lower()

    res_bad_year = client.put(f"/api/pmb/approve/{calon_id}", json={"tahun": 1800})
    assert res_bad_year.status_code == 400

    with pytest.raises(ValueError):
        generate_nim(tahun=2025, kode_prodi="01", db=db_session)
