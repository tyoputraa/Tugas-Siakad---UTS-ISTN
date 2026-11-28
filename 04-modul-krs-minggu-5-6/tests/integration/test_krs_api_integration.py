from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.krs_service import KRSManager

NIM_SEED = "2025001-0001"


def test_01_add_course_success(krs_client: TestClient) -> None:
    response = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF201", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["nim"] == NIM_SEED
    assert data["status"] == "DRAFT"
    assert data["total_sks"] == 4
    assert len(data["details"]) == 1
    assert data["details"][0]["kode_mk"] == "IF201"


def test_02_remove_course_success(krs_client: TestClient) -> None:
    krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF201", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    response = krs_client.delete(
        f"/api/krs/{NIM_SEED}/courses/IF201",
        params={"semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_sks"] == 0
    assert data["details"] == []


def test_03_total_sks_cannot_exceed_24(krs_client: TestClient) -> None:
    courses_22_sks = ["IF201", "IF203", "IF205", "IF206", "IF207", "IF208", "IF209"]
    for kode in courses_22_sks:
        res = krs_client.post(
            f"/api/krs/{NIM_SEED}/courses",
            json={"kode_mk": kode, "semester": 2, "tahun_akademik": "2026/2027"},
        )
        assert res.status_code == 201

    res_over = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF101", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res_over.status_code == 400
    assert "24 sks" in res_over.json()["detail"].lower()


def test_04_add_course_without_prerequisite_fails(krs_client: TestClient) -> None:
    response = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF202", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert response.status_code == 400
    detail = response.json()["detail"]
    assert "Prasyarat tidak terpenuhi" in detail
    assert "IF102" in detail


def test_05_schedule_conflict_fails(krs_client: TestClient) -> None:
    res1 = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF203", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res1.status_code == 201

    res2 = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF204", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res2.status_code == 400
    assert "bentrok" in res2.json()["detail"].lower()


def test_06_duplicate_course_rejected(krs_client: TestClient) -> None:
    res1 = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF203", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res1.status_code == 201

    res2 = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF203", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res2.status_code == 400
    assert "sudah terdaftar" in res2.json()["detail"].lower()


def test_07_cannot_approve_directly_from_draft(krs_client: TestClient) -> None:
    krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF203", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    res_approve = krs_client.post(
        f"/api/krs/{NIM_SEED}/approve",
        json={"dosen_pa_id": "DSN-001", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res_approve.status_code == 400
    assert "DRAFT" in res_approve.json()["detail"]


def test_08_and_09_submit_and_approve_krs_flow(krs_client: TestClient) -> None:
    krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF201", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF203", "semester": 2, "tahun_akademik": "2026/2027"},
    )

    res_validate = krs_client.post(
        f"/api/krs/{NIM_SEED}/validate",
        params={"semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res_validate.status_code == 200
    assert res_validate.json()["valid"] is True

    res_submit = krs_client.post(
        f"/api/krs/{NIM_SEED}/submit",
        params={"semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res_submit.status_code == 200
    assert res_submit.json()["status"] == "SUBMITTED"

    res_approve = krs_client.post(
        f"/api/krs/{NIM_SEED}/approve",
        json={"dosen_pa_id": "DSN-001", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res_approve.status_code == 200
    assert res_approve.json()["status"] == "APPROVED"
    assert res_approve.json()["dosen_pa_id"] == "DSN-001"


def test_10_revision_and_resubmit_flow(krs_client: TestClient) -> None:
    krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF201", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    krs_client.post(
        f"/api/krs/{NIM_SEED}/submit",
        params={"semester": 2, "tahun_akademik": "2026/2027"},
    )

    res_rev = krs_client.post(
        f"/api/krs/{NIM_SEED}/revision",
        json={
            "dosen_pa_id": "DSN-001",
            "catatan_revisi": "Tambahkan Basis Data (IF203).",
            "semester": 2,
            "tahun_akademik": "2026/2027",
        },
    )
    assert res_rev.status_code == 200
    assert res_rev.json()["status"] == "REVISION"

    res_add = krs_client.post(
        f"/api/krs/{NIM_SEED}/courses",
        json={"kode_mk": "IF203", "semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res_add.status_code == 201
    assert res_add.json()["total_sks"] == 7

    res_resubmit = krs_client.post(
        f"/api/krs/{NIM_SEED}/submit",
        params={"semester": 2, "tahun_akademik": "2026/2027"},
    )
    assert res_resubmit.status_code == 200
    assert res_resubmit.json()["status"] == "SUBMITTED"


def test_complex_prerequisite_query_and_explain(krs_db_session: Session) -> None:
    manager = KRSManager(krs_db_session)
    unmet_if202 = manager.check_course_prerequisites(nim=NIM_SEED, kode_mk="IF202", semester=2)
    assert len(unmet_if202) == 1
    assert unmet_if202[0]["kode_mk"] == "IF102"

    unmet_if201 = manager.check_course_prerequisites(nim=NIM_SEED, kode_mk="IF201", semester=2)
    assert unmet_if201 == []

    plan_rows = krs_db_session.execute(
        text(
            """
            EXPLAIN QUERY PLAN
            SELECT p.prasyarat_kode_mk
            FROM prerequisite p
            JOIN matakuliah mk_req ON mk_req.kode_mk = p.prasyarat_kode_mk
            JOIN skala_nilai sn_req ON sn_req.huruf = p.min_nilai
            WHERE p.kode_mk = 'IF202'
              AND NOT EXISTS (
                  SELECT 1
                  FROM krs k_prev
                  JOIN krs_detail kd_prev ON kd_prev.krs_id = k_prev.id
                  JOIN skala_nilai sn_mhs ON sn_mhs.huruf = kd_prev.nilai_huruf
                  WHERE k_prev.nim = '2025001-0001'
                    AND k_prev.semester < 2
                    AND k_prev.status = 'APPROVED'
                    AND kd_prev.kode_mk = p.prasyarat_kode_mk
                    AND sn_mhs.bobot >= sn_req.bobot
              )
            """
        )
    ).all()
    assert len(plan_rows) > 0
