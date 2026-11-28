from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import CalonMahasiswa, JalurMasuk, ProgramStudi, StatusPendaftaran
from app.services.pmb_service import seed_reference_data


def _valid_payload(**overrides) -> dict:
    payload = {
        "nama_lengkap": "Budi Santoso",
        "email": "budi.santoso@example.com",
        "phone": "081234567890",
        "tanggal_lahir": "2006-05-14",
        "alamat": "Jl. Merdeka No. 10, Jakarta",
        "program_studi_id": 1,
        "jalur_masuk_id": 1,
    }
    payload.update(overrides)
    return payload


def test_register_success(client: TestClient, db_session: Session) -> None:
    response = client.post("/api/pmb/register", json=_valid_payload())
    assert response.status_code == 201

    data = response.json()
    assert data["id"] >= 1
    assert data["nama_lengkap"] == "Budi Santoso"
    assert data["email"] == "budi.santoso@example.com"
    assert data["phone"] == "081234567890"
    assert data["status"] == StatusPendaftaran.PENDING.value
    assert data["approved_at"] is None
    assert data["program_studi"]["kode"] == "001"
    assert data["jalur_masuk"]["kode"] == "SNBP"

    saved = db_session.get(CalonMahasiswa, data["id"])
    assert saved is not None
    assert saved.status == "pending"


@pytest.mark.parametrize(
    "phone_input,expected",
    [
        ("081234567890", "081234567890"),
        ("+62812-3456-7890", "+6281234567890"),
        ("62812 3456 7890", "6281234567890"),
    ],
)
def test_register_valid_indonesian_phone_formats(
    client: TestClient,
    phone_input: str,
    expected: str,
) -> None:
    response = client.post(
        "/api/pmb/register",
        json=_valid_payload(
            email=f"user.{abs(hash(phone_input))}@example.com",
            phone=phone_input,
        ),
    )
    assert response.status_code == 201
    assert response.json()["phone"] == expected


def test_register_duplicate_email(client: TestClient) -> None:
    first = client.post("/api/pmb/register", json=_valid_payload())
    assert first.status_code == 201

    second = client.post(
        "/api/pmb/register",
        json=_valid_payload(email="BUDI.SANTOSO@EXAMPLE.COM"),
    )
    assert second.status_code == 409
    assert "sudah terdaftar" in second.json()["detail"].lower()


@pytest.mark.parametrize(
    "invalid_email",
    ["budi", "budi@", "@example.com", "budi@.com", "budi santoso@example.com"],
)
def test_register_invalid_email(client: TestClient, invalid_email: str) -> None:
    response = client.post(
        "/api/pmb/register",
        json=_valid_payload(email=invalid_email),
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Validasi input gagal."


@pytest.mark.parametrize(
    "invalid_phone",
    ["1234567890", "02112345678", "08012345678", "08123", "+14155552671"],
)
def test_register_invalid_phone_format(client: TestClient, invalid_phone: str) -> None:
    response = client.post(
        "/api/pmb/register",
        json=_valid_payload(phone=invalid_phone),
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Validasi input gagal."


def test_register_invalid_program_studi_fk(client: TestClient) -> None:
    response = client.post(
        "/api/pmb/register",
        json=_valid_payload(program_studi_id=999),
    )
    assert response.status_code == 400
    assert "program studi" in response.json()["detail"].lower()


def test_register_invalid_jalur_masuk_fk(client: TestClient) -> None:
    response = client.post(
        "/api/pmb/register",
        json=_valid_payload(jalur_masuk_id=999),
    )
    assert response.status_code == 400
    assert "jalur masuk" in response.json()["detail"].lower()


def test_register_invalid_birth_date_and_blank_name(client: TestClient) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    res_date = client.post(
        "/api/pmb/register",
        json=_valid_payload(tanggal_lahir=tomorrow),
    )
    assert res_date.status_code == 400

    res_blank = client.post(
        "/api/pmb/register",
        json=_valid_payload(nama_lengkap="   "),
    )
    assert res_blank.status_code == 400


def test_database_foreign_key_constraint_enforced(db_session: Session) -> None:
    invalid_calon = CalonMahasiswa(
        nama_lengkap="Andi Wijaya",
        email="andi.fk@example.com",
        phone="081234567891",
        tanggal_lahir=date(2005, 1, 10),
        alamat="Jl. Sudirman No. 5",
        program_studi_id=9999,
        jalur_masuk_id=1,
        status=StatusPendaftaran.PENDING.value,
    )
    db_session.add(invalid_calon)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_database_status_constraint_and_initial_status(db_session: Session) -> None:
    calon = CalonMahasiswa(
        nama_lengkap="Siti Aminah",
        email="siti@example.com",
        phone="081234567892",
        tanggal_lahir=date(2006, 3, 20),
        alamat="Jl. Diponegoro No. 2",
        program_studi_id=1,
        jalur_masuk_id=2,
    )
    db_session.add(calon)
    db_session.commit()
    db_session.refresh(calon)
    assert calon.status == "pending"

    invalid_status = CalonMahasiswa(
        nama_lengkap="Invalid Status",
        email="invalid.status@example.com",
        phone="081234567893",
        tanggal_lahir=date(2006, 3, 20),
        alamat="Jl. Diponegoro No. 3",
        program_studi_id=1,
        jalur_masuk_id=2,
        status="unknown_status",
    )
    db_session.add(invalid_status)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_database_relationships(db_session: Session) -> None:
    calon = CalonMahasiswa(
        nama_lengkap="Dewi Lestari",
        email="dewi@example.com",
        phone="081345678901",
        tanggal_lahir=date(2006, 8, 17),
        alamat="Jl. Gatot Subroto No. 8",
        program_studi_id=1,
        jalur_masuk_id=1,
    )
    db_session.add(calon)
    db_session.commit()
    db_session.refresh(calon)

    prodi = db_session.get(ProgramStudi, 1)
    jalur = db_session.get(JalurMasuk, 1)

    assert prodi is not None
    assert jalur is not None
    assert calon.program_studi.nama == "Teknik Informatika"
    assert calon.jalur_masuk.kode == "SNBP"
    assert any(item.email == "dewi@example.com" for item in prodi.calon_mahasiswa)
    assert any(item.email == "dewi@example.com" for item in jalur.calon_mahasiswa)


def test_seed_reference_data_is_idempotent(db_session: Session) -> None:
    seed_reference_data(db_session)
    assert db_session.query(ProgramStudi).count() == 3
    assert db_session.query(JalurMasuk).count() == 3
