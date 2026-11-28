"""Integration test untuk REST API, seluruh 8 halaman web, autentikasi, audit trail, dan PDF generator."""

from __future__ import annotations

import io
from datetime import date

from fastapi.testclient import TestClient
from pypdf import PdfReader


def test_all_eight_pages_and_login_return_200(client: TestClient):
    """Pastikan seluruh 8 halaman dashboard + login + print preview dapat diakses tanpa error."""
    routes = [
        "/",
        "/login",
        "/mahasiswa",
        "/mata-kuliah",
        "/input-nilai",
        "/daftar-nilai",
        "/kalkulator-ipk",
        "/transkrip",
        "/transkrip/251636001/print",
        "/audit-trail",
    ]
    for path in routes:
        resp = client.get(path)
        assert resp.status_code == 200, f"Halaman {path} gagal dimuat (HTTP {resp.status_code})"


def test_auth_login_and_me_flow(client: TestClient):
    """Login dosen berhasil menyimpan session cookie dan gagal untuk password salah."""
    bad = client.post("/api/auth/login", json={"username": "dosen1", "password": "salah"})
    assert bad.status_code == 401

    ok = client.post("/api/auth/login", json={"username": "dosen1", "password": "dosen123"})
    assert ok.status_code == 200
    assert ok.json()["user"]["username"] == "dosen1"

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["authenticated"] is True
    assert me.json()["full_name"] == "Dr. Budi Santoso, M.T."


def test_api_attendance_rule_and_grade_lifecycle(client: TestClient):
    """Uji end-to-end: presensi < 75% ditolak, input nilai sukses, edit mencatat audit trail & update IPK."""
    courses = client.get("/api/courses").json()["items"]
    semesters = client.get("/api/semesters").json()["items"]
    course_id = courses[0]["id"]
    sem_id = semesters[0]["id"]

    # 1. Presensi 70% harus ditolak oleh backend
    rejected = client.post(
        "/api/grades",
        json={
            "nim": "251636007",  # Bagas Pratama (belum punya nilai)
            "course_id": course_id,
            "semester_id": sem_id,
            "letter_grade": "A",
            "attendance_pct": 70.0,
        },
    )
    assert rejected.status_code == 422

    # 2. Input nilai valid (presensi 85%, nilai B -> IPK otomatis 3.00)
    created = client.post(
        "/api/grades",
        json={
            "nim": "251636007",
            "course_id": course_id,
            "semester_id": sem_id,
            "letter_grade": "B",
            "attendance_pct": 85.0,
        },
    )
    assert created.status_code == 201
    grade_id = created.json()["data"]["id"]
    assert created.json()["data"]["updated_student_ipk"] == 3.0

    # 3. Duplikasi di semester sama harus ditolak (409)
    dup = client.post(
        "/api/grades",
        json={
            "nim": "251636007",
            "course_id": course_id,
            "semester_id": sem_id,
            "letter_grade": "A",
            "attendance_pct": 90.0,
        },
    )
    assert dup.status_code == 409

    # 4. Edit nilai dari B -> A dengan alasan perubahan -> IPK otomatis 4.00 & tercatat di audit trail
    edited = client.put(
        f"/api/grades/{grade_id}",
        json={
            "letter_grade": "A",
            "attendance_pct": 90.0,
            "changed_by": "Dr. Budi Santoso, M.T.",
            "reason": "Revisi nilai setelah presentasi perbaikan proyek akhir",
        },
    )
    assert edited.status_code == 200
    assert edited.json()["data"]["updated_student_ipk"] == 4.0

    # 5. Periksa audit trail per mahasiswa (membaca database view v_student_grade_history)
    audit = client.get("/api/audit-trail/student/251636007")
    assert audit.status_code == 200
    items = audit.json()["items"]
    assert len(items) == 1
    assert items[0]["old_value"] == "B (3.00)"
    assert items[0]["new_value"] == "A (4.00)"
    assert "Revisi nilai" in items[0]["reason"]


def test_pdf_transcript_generation_and_content(client: TestClient):
    """Uji endpoint unduh PDF transkrip menghasilkan dokumen PDF resmi yang valid dan berisi data dinamis DB."""
    resp = client.get("/api/transcripts/251636001/pdf")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert "Transkrip_Akademik_251636001.pdf" in resp.headers["content-disposition"]
    assert resp.content.startswith(b"%PDF-")
    assert len(resp.content) > 2000

    # Ekstrak teks PDF dengan pypdf dan pastikan seluruh komponen wajib ada
    reader = PdfReader(io.BytesIO(resp.content))
    assert len(reader.pages) >= 1
    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)

    assert "TRANSKRIP AKADEMIK" in full_text
    assert "251636001" in full_text
    assert "Zulkarnaen Putra Prasetyo" in full_text
    assert "Teknik Informatika" in full_text
    assert "IF101" in full_text
    assert "Subtotal Semester" in full_text
    assert "Total SKS Lulus" in full_text
    assert "Predikat Kelulusan" in full_text
    assert "Cum Laude" in full_text
    assert "Prof. Dr. Ir. Ahmad Fauzi" in full_text


def test_pdf_transcript_for_student_without_grades(client: TestClient):
    """Mahasiswa tanpa nilai tetap bisa menghasilkan PDF dengan pesan kelengkapan data yang sesuai."""
    resp = client.get("/api/transcripts/251636007/pdf")
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(resp.content))
    full_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "Bagas Pratama" in full_text
    assert "0.00" in full_text
    assert "Belum Ada Nilai" in full_text


def test_full_9_step_lecturer_workflow_e2e(client: TestClient):
    """Integration Test 9 Langkah Wajib Minggu 10:
    1. Dosen login -> 2. Pilih mahasiswa -> 3. Input nilai -> 4. Tersimpan di DB ->
    5. Hitung ulang IPS & IPK -> 6. Edit nilai tercatat di audit trail ->
    7. Buka halaman transkrip -> 8. Generate PDF -> 9. Unduh & verifikasi isi PDF.
    """
    # 1. Dosen login ke aplikasi
    login_resp = client.post(
        "/api/auth/login",
        json={"username": "dosen2", "password": "dosen123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["full_name"] == "Prof. Dr. Siti Rahmawati, M.Sc."

    # 2. Dosen memilih mahasiswa (251636007 - Bagas Pratama, awal belum ada nilai)
    students_resp = client.get("/api/students", params={"search": "251636007"})
    assert students_resp.status_code == 200
    student = students_resp.json()["items"][0]
    assert student["nim"] == "251636007"
    assert student["ipk"] == 0.0

    courses = {c["code"]: c for c in client.get("/api/courses").json()["items"]}
    semesters = {s["code"]: s for s in client.get("/api/semesters").json()["items"]}
    sem_active = semesters["20252"]

    # 3. Dosen menginput 2 nilai (IF101 = 4 SKS nilai B, IF102 = 3 SKS nilai A)
    g1 = client.post(
        "/api/grades",
        json={
            "nim": "251636007",
            "course_id": courses["IF101"]["id"],
            "semester_id": sem_active["id"],
            "letter_grade": "B",
            "attendance_pct": 90.0,
        },
    )
    assert g1.status_code == 201
    g1_id = g1.json()["data"]["id"]

    g2 = client.post(
        "/api/grades",
        json={
            "nim": "251636007",
            "course_id": courses["IF102"]["id"],
            "semester_id": sem_active["id"],
            "letter_grade": "A",
            "attendance_pct": 95.0,
        },
    )
    assert g2.status_code == 201

    # 4. Pastikan nilai tersimpan di database
    grades_resp = client.get("/api/grades", params={"nim": "251636007"})
    assert grades_resp.status_code == 200
    assert grades_resp.json()["total"] == 2

    # 5. Sistem menghitung ulang IPS & IPK: (4*3.0 + 3*4.0) / 7 = 24 / 7 = 3.43
    ips_resp = client.get(
        "/api/gpa/ips", params={"nim": "251636007", "semester": sem_active["code"]}
    )
    ipk_resp = client.get("/api/gpa/ipk", params={"nim": "251636007"})
    assert ips_resp.status_code == 200 and ips_resp.json()["ips"] == 3.43
    assert ipk_resp.status_code == 200 and ipk_resp.json()["ipk"] == 3.43
    assert ipk_resp.json()["predikat"] == "Sangat Memuaskan"

    # 6. Edit nilai IF101 dari B -> A; sistem mencatat audit trail dengan identitas dosen yang login
    edit_resp = client.put(
        f"/api/grades/{g1_id}",
        json={
            "letter_grade": "A",
            "attendance_pct": 92.0,
            "reason": "Koreksi komponen praktikum dan proyek akhir semester",
        },
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["data"]["updated_student_ipk"] == 4.0

    audit_resp = client.get("/api/audit-trail/student/251636007")
    assert audit_resp.status_code == 200
    assert audit_resp.json()["total"] == 1
    log = audit_resp.json()["items"][0]
    assert log["old_value"] == "B (3.00)"
    assert log["new_value"] == "A (4.00)"
    assert log["changed_by"] == "Prof. Dr. Siti Rahmawati, M.Sc."
    assert "Koreksi komponen praktikum" in log["reason"]

    # 7. Dosen membuka halaman transkrip HTML
    page_resp = client.get("/transkrip", params={"nim": "251636007"})
    assert page_resp.status_code == 200
    assert "Bagas Pratama" in page_resp.text
    assert "4.00" in page_resp.text
    assert "Cum Laude" in page_resp.text
    assert "/static/img/ttd_dekan.svg" in page_resp.text

    # 8 & 9. Sistem menghasilkan & mengunduh PDF yang valid dan dapat dibaca
    pdf_resp = client.get("/api/transcripts/251636007/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert 'filename="Transkrip_Akademik_251636007.pdf"' in pdf_resp.headers["content-disposition"]
    assert pdf_resp.headers["x-transcript-ipk"] == "4.00"
    assert pdf_resp.content.startswith(b"%PDF-")

    reader = PdfReader(io.BytesIO(pdf_resp.content))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "TRANSKRIP AKADEMIK" in pdf_text
    assert "251636007" in pdf_text
    assert "Bagas Pratama" in pdf_text
    assert "IF101" in pdf_text
    assert "IF102" in pdf_text
    assert "4.00" in pdf_text
    assert "Cum Laude" in pdf_text
    assert "Prof. Dr. Ir. Ahmad Fauzi" in pdf_text


def test_audit_trail_date_filter_and_readonly_api(client: TestClient):
    """Uji filter tanggal perubahan pada audit trail serta perlindungan read-only API."""
    today_iso = date.today().isoformat()

    # Filter hari ini mengembalikan 5 catatan hasil seed
    today_res = client.get(
        "/api/audit-trail", params={"date_from": today_iso, "date_to": today_iso}
    )
    assert today_res.status_code == 200
    assert today_res.json()["total"] == 5

    # Filter tanggal masa depan mengembalikan 0 catatan
    future_res = client.get(
        "/api/audit-trail", params={"date_from": "2099-01-01", "date_to": "2099-12-31"}
    )
    assert future_res.status_code == 200
    assert future_res.json()["total"] == 0

    # Format tanggal salah mengembalikan HTTP 400
    bad_date = client.get("/api/audit-trail", params={"date_from": "25-11-2026"})
    assert bad_date.status_code == 400

    # Endpoint audit trail tidak menyediakan PUT / DELETE (tidak bisa diubah sembarangan)
    assert client.put("/api/audit-trail").status_code == 405
    assert client.delete("/api/audit-trail").status_code == 405


def test_cross_module_ipk_consistency_including_course_sks_update(client: TestClient):
    """Pastikan IPK di Dashboard, Data Mahasiswa, Kalkulator IPK, Transkrip, dan PDF selalu identik,
    termasuk setelah perubahan bobot SKS mata kuliah.
    """
    students = client.get("/api/students").json()["items"]
    dashboard = client.get("/api/dashboard").json()
    top_map = {s["nim"]: s["ipk_formatted"] for s in dashboard["top_students"]}

    for st in students:
        nim = st["nim"]
        ipk_calc = client.get("/api/gpa/ipk", params={"nim": nim}).json()
        transcript = client.get(f"/api/transcripts/{nim}").json()
        pdf_resp = client.get(f"/api/transcripts/{nim}/pdf")

        assert st["ipk_formatted"] == ipk_calc["ipk_formatted"]
        assert st["ipk_formatted"] == transcript["summary"]["ipk_formatted"]
        assert st["ipk_formatted"] == pdf_resp.headers["x-transcript-ipk"]
        if nim in top_map:
            assert st["ipk_formatted"] == top_map[nim]

    # Ubah SKS mata kuliah IF103 (dari 2 SKS -> 4 SKS) lalu verifikasi IPK tetap sinkron 100%
    courses = {c["code"]: c for c in client.get("/api/courses").json()["items"]}
    upd = client.put(f"/api/courses/{courses['IF103']['id']}", json={"sks": 4})
    assert upd.status_code == 200

    st_after = client.get("/api/students/251636001").json()
    tr_after = client.get("/api/transcripts/251636001").json()
    pdf_after = client.get("/api/transcripts/251636001/pdf")
    assert st_after["ipk_formatted"] == tr_after["summary"]["ipk_formatted"]
    assert st_after["ipk_formatted"] == pdf_after.headers["x-transcript-ipk"]
    assert st_after["total_sks"] == tr_after["summary"]["total_sks"]
