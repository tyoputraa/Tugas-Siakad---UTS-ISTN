"""REST API routes untuk seluruh fitur Modul Nilai & Transkrip Akademik."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.academic_rules import (
    get_academic_rules_summary,
    get_graduation_predicate,
    get_predicate_badge,
)
from app.core.security import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    create_session_token,
    parse_session_token,
    verify_password,
)
from app.db.database import get_db
from app.db.models import Course, Grade, Semester, Student, User
from app.schemas.schemas import (
    CourseCreate,
    CourseUpdate,
    GradeCreate,
    GradeUpdate,
    LoginRequest,
    SemesterCreate,
    StudentCreate,
    StudentUpdate,
)
from app.services.gpa_calculator import (
    calculate_ipk_detail,
    calculate_ips_detail,
    get_transcript,
    sync_students_for_course,
)
from app.services.grade_service import (
    DomainValidationError,
    DuplicateResourceError,
    ResourceNotFoundError,
    create_grade,
    delete_grade,
    get_dashboard_summary,
    list_audit_trail,
    list_grades,
    update_grade,
)
from app.services.pdf_generator import generate_transcript_pdf

router = APIRouter(prefix="/api", tags=["API Akademik"])


def get_current_actor(request: Request) -> dict:
    """Ambil info pengguna dari signed session cookie, atau default dosen demo."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    session_data = parse_session_token(token)
    if session_data:
        return {
            "authenticated": True,
            "user_id": session_data["user_id"],
            "username": session_data["username"],
            "full_name": session_data["full_name"],
            "role": session_data["role"],
        }
    return {
        "authenticated": False,
        "user_id": None,
        "username": "dosen1",
        "full_name": "Dr. Budi Santoso, M.T.",
        "role": "dosen",
    }


def _serialize_student(s: Student) -> dict:
    return {
        "id": s.id,
        "nim": s.nim,
        "name": s.name,
        "program_studi": s.program_studi,
        "angkatan": s.angkatan,
        "email": s.email or "",
        "status": s.status,
        "ipk": round(float(s.ipk), 2),
        "ipk_formatted": f"{s.ipk:.2f}",
        "total_sks": int(s.total_sks),
        "predikat": get_graduation_predicate(s.ipk, s.total_sks),
        "predicate_badge": get_predicate_badge(s.ipk, s.total_sks),
    }


def _serialize_course(c: Course) -> dict:
    return {
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "sks": c.sks,
        "recommended_semester": c.recommended_semester,
        "lecturer_name": c.lecturer_name or "",
    }


def _serialize_semester(sem: Semester) -> dict:
    return {
        "id": sem.id,
        "code": sem.code,
        "name": sem.name,
        "academic_year": sem.academic_year,
        "term": sem.term,
        "semester_order": sem.semester_order,
        "is_active": sem.is_active,
    }


# ==================== AUTH ====================


@router.post("/auth/login")
def api_login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.execute(
        select(User).where(User.username == payload.username.strip())
    ).scalar_one_or_none()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Username atau password tidak sesuai.",
        )

    token = create_session_token(
        user_id=user.id,
        username=user.username,
        role=user.role,
        full_name=user.full_name,
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_MAX_AGE_SECONDS,
    )
    return {
        "message": f"Selamat datang, {user.full_name}!",
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "nidn": user.nidn,
            "email": user.email,
            "role": user.role,
        },
    }


@router.post("/auth/logout")
def api_logout(response: Response):
    response.delete_cookie(SESSION_COOKIE_NAME)
    return {"message": "Anda berhasil keluar dari sesi."}


@router.get("/auth/me")
def api_me(request: Request):
    return get_current_actor(request)


# ==================== RULES & DASHBOARD ====================


@router.get("/rules")
def api_academic_rules():
    return get_academic_rules_summary()


@router.get("/dashboard")
def api_dashboard(db: Session = Depends(get_db)):
    return get_dashboard_summary(db)


# ==================== STUDENTS ====================


@router.get("/students")
def api_list_students(
    search: Optional[str] = Query(default=None),
    program_studi: Optional[str] = Query(default=None),
    angkatan: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    stmt = select(Student)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Student.nim.ilike(pattern)
            | Student.name.ilike(pattern)
            | Student.program_studi.ilike(pattern)
        )
    if program_studi:
        stmt = stmt.where(Student.program_studi == program_studi.strip())
    if angkatan:
        stmt = stmt.where(Student.angkatan == angkatan)
    if status_filter:
        stmt = stmt.where(Student.status == status_filter.strip())

    stmt = stmt.order_by(Student.nim.asc())
    students = list(db.execute(stmt).scalars().all())
    return {"items": [_serialize_student(s) for s in students], "total": len(students)}


@router.get("/students/{nim}")
def api_get_student(nim: str, db: Session = Depends(get_db)):
    student = db.execute(select(Student).where(Student.nim == nim.strip())).scalar_one_or_none()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mahasiswa dengan NIM '{nim}' tidak ditemukan.",
        )
    return _serialize_student(student)


@router.post("/students", status_code=status.HTTP_201_CREATED)
def api_create_student(payload: StudentCreate, db: Session = Depends(get_db)):
    existing = db.execute(select(Student).where(Student.nim == payload.nim)).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Mahasiswa dengan NIM '{payload.nim}' sudah terdaftar.",
        )
    student = Student(
        nim=payload.nim,
        name=payload.name,
        program_studi=payload.program_studi,
        angkatan=payload.angkatan,
        email=payload.email.strip() if payload.email else None,
        status=payload.status,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return {"message": "Data mahasiswa berhasil ditambahkan.", "data": _serialize_student(student)}


@router.put("/students/{student_id}")
def api_update_student(student_id: int, payload: StudentUpdate, db: Session = Depends(get_db)):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Data mahasiswa tidak ditemukan.")

    if payload.name is not None:
        student.name = payload.name.strip()
    if payload.program_studi is not None:
        student.program_studi = payload.program_studi.strip()
    if payload.angkatan is not None:
        student.angkatan = payload.angkatan
    if payload.email is not None:
        student.email = payload.email.strip() or None
    if payload.status is not None:
        student.status = payload.status.strip()

    db.commit()
    db.refresh(student)
    return {"message": "Data mahasiswa berhasil diperbarui.", "data": _serialize_student(student)}


@router.delete("/students/{student_id}")
def api_delete_student(student_id: int, db: Session = Depends(get_db)):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Data mahasiswa tidak ditemukan.")
    db.delete(student)
    db.commit()
    return {"message": f"Data mahasiswa {student.name} ({student.nim}) berhasil dihapus."}


# ==================== COURSES ====================


@router.get("/courses")
def api_list_courses(
    search: Optional[str] = Query(default=None),
    sks: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Course)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Course.code.ilike(pattern)
            | Course.name.ilike(pattern)
            | Course.lecturer_name.ilike(pattern)
        )
    if sks:
        stmt = stmt.where(Course.sks == sks)
    stmt = stmt.order_by(Course.recommended_semester.asc().nullslast(), Course.code.asc())
    courses = list(db.execute(stmt).scalars().all())
    return {"items": [_serialize_course(c) for c in courses], "total": len(courses)}


@router.post("/courses", status_code=status.HTTP_201_CREATED)
def api_create_course(payload: CourseCreate, db: Session = Depends(get_db)):
    existing = db.execute(select(Course).where(Course.code == payload.code)).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Mata kuliah dengan kode '{payload.code}' sudah ada.",
        )
    course = Course(
        code=payload.code,
        name=payload.name,
        sks=payload.sks,
        recommended_semester=payload.recommended_semester,
        lecturer_name=payload.lecturer_name.strip() if payload.lecturer_name else None,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return {"message": "Mata kuliah berhasil ditambahkan.", "data": _serialize_course(course)}


@router.put("/courses/{course_id}")
def api_update_course(course_id: int, payload: CourseUpdate, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Mata kuliah tidak ditemukan.")

    if payload.code is not None:
        new_code = payload.code.strip().upper()
        dup = db.execute(
            select(Course).where(Course.code == new_code, Course.id != course_id)
        ).scalar_one_or_none()
        if dup:
            raise HTTPException(
                status_code=409,
                detail=f"Kode mata kuliah '{new_code}' sudah digunakan.",
            )
        course.code = new_code
    sks_changed = False
    if payload.name is not None:
        course.name = payload.name.strip()
    if payload.sks is not None and payload.sks != course.sks:
        course.sks = payload.sks
        sks_changed = True
    if payload.recommended_semester is not None:
        course.recommended_semester = payload.recommended_semester
    if payload.lecturer_name is not None:
        course.lecturer_name = payload.lecturer_name.strip() or None

    db.flush()
    recalculated_students = sync_students_for_course(db, course_id) if sks_changed else 0
    db.commit()
    db.refresh(course)
    msg = "Mata kuliah berhasil diperbarui."
    if recalculated_students > 0:
        msg += f" IPK untuk {recalculated_students} mahasiswa terkait telah dihitung ulang otomatis."
    return {"message": msg, "data": _serialize_course(course)}


@router.delete("/courses/{course_id}")
def api_delete_course(course_id: int, db: Session = Depends(get_db)):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Mata kuliah tidak ditemukan.")
    used_count = db.execute(
        select(func.count(Grade.id)).where(Grade.course_id == course_id)
    ).scalar() or 0
    if used_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Mata kuliah '{course.code}' tidak dapat dihapus karena masih digunakan pada {used_count} data nilai mahasiswa.",
        )
    try:
        db.delete(course)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Mata kuliah masih terhubung dengan data nilai."
        ) from exc
    return {"message": f"Mata kuliah {course.code} - {course.name} berhasil dihapus."}


# ==================== SEMESTERS ====================


@router.get("/semesters")
def api_list_semesters(db: Session = Depends(get_db)):
    semesters = list(
        db.execute(select(Semester).order_by(Semester.semester_order.asc(), Semester.code.asc()))
        .scalars()
        .all()
    )
    return {"items": [_serialize_semester(sem) for sem in semesters], "total": len(semesters)}


@router.post("/semesters", status_code=status.HTTP_201_CREATED)
def api_create_semester(payload: SemesterCreate, db: Session = Depends(get_db)):
    existing = db.execute(
        select(Semester).where(Semester.code == payload.code.strip())
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Semester dengan kode '{payload.code}' sudah ada.",
        )

    if payload.is_active:
        for s in db.execute(select(Semester).where(Semester.is_active.is_(True))).scalars().all():
            s.is_active = False

    sem = Semester(
        code=payload.code.strip(),
        name=payload.name.strip(),
        academic_year=payload.academic_year.strip(),
        term=payload.term.strip(),
        semester_order=payload.semester_order,
        is_active=payload.is_active,
    )
    db.add(sem)
    db.commit()
    db.refresh(sem)
    return {"message": "Semester berhasil ditambahkan.", "data": _serialize_semester(sem)}


@router.put("/semesters/{semester_id}/activate")
def api_activate_semester(semester_id: int, db: Session = Depends(get_db)):
    sem = db.get(Semester, semester_id)
    if not sem:
        raise HTTPException(status_code=404, detail="Semester tidak ditemukan.")
    for s in db.execute(select(Semester)).scalars().all():
        s.is_active = s.id == semester_id
    db.commit()
    return {"message": f"Semester {sem.name} ditetapkan sebagai semester aktif."}


# ==================== GRADES ====================


@router.get("/grades")
def api_list_grades(
    search: Optional[str] = Query(default=None),
    nim: Optional[str] = Query(default=None),
    course_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    letter_grade: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    items = list_grades(
        db,
        search=search,
        nim=nim,
        course_id=course_id,
        semester_id=semester_id,
        letter_grade=letter_grade,
    )
    return {"items": items, "total": len(items)}


@router.post("/grades", status_code=status.HTTP_201_CREATED)
def api_create_grade(
    payload: GradeCreate, request: Request, db: Session = Depends(get_db)
):
    actor = get_current_actor(request)
    try:
        data = create_grade(db, payload, actor_name=actor["full_name"])
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DuplicateResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DomainValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "message": (
            f"Nilai {data['letter_grade']} ({data['numeric_grade']:.2f}) berhasil disimpan. "
            f"IPK mahasiswa diperbarui otomatis menjadi {data['updated_student_ipk']:.2f}."
        ),
        "data": data,
    }


@router.put("/grades/{grade_id}")
def api_update_grade(
    grade_id: int,
    payload: GradeUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    actor = get_current_actor(request)
    try:
        data = update_grade(db, grade_id, payload, actor_name=actor["full_name"])
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DomainValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "message": (
            f"Nilai berhasil diubah menjadi {data['letter_grade']} ({data['numeric_grade']:.2f}). "
            f"Perubahan tercatat di audit trail dan IPK terbaru: {data['updated_student_ipk']:.2f}."
        ),
        "data": data,
    }


@router.delete("/grades/{grade_id}")
def api_delete_grade(grade_id: int, db: Session = Depends(get_db)):
    try:
        res = delete_grade(db, grade_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "message": (
            f"Data nilai berhasil dihapus. IPK mahasiswa diperbarui menjadi "
            f"{res['updated_student_ipk']:.2f}."
        ),
        "data": res,
    }


# ==================== GPA CALCULATOR ====================


@router.get("/gpa/ips")
def api_calculate_ips(
    nim: str = Query(..., description="NIM Mahasiswa"),
    semester: str = Query(..., description="ID atau Kode Semester"),
    db: Session = Depends(get_db),
):
    try:
        return calculate_ips_detail(nim=nim, semester=semester, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/gpa/ipk")
def api_calculate_ipk(
    nim: str = Query(..., description="NIM Mahasiswa"),
    db: Session = Depends(get_db),
):
    try:
        return calculate_ipk_detail(nim=nim, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ==================== TRANSCRIPT & PDF ====================


@router.get("/transcripts/{nim}")
def api_get_transcript(nim: str, db: Session = Depends(get_db)):
    try:
        return get_transcript(nim=nim, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/transcripts/{nim}/pdf")
def api_download_transcript_pdf(nim: str, db: Session = Depends(get_db)):
    try:
        transcript = get_transcript(nim=nim, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    pdf_bytes = generate_transcript_pdf(transcript)
    safe_nim = "".join(ch for ch in transcript["student"]["nim"] if ch.isalnum() or ch in ("-", "_"))
    filename = f"Transkrip_Akademik_{safe_nim}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Transcript-Student-NIM": transcript["student"]["nim"],
            "X-Transcript-IPK": transcript["summary"]["ipk_formatted"],
        },
    )


# ==================== AUDIT TRAIL ====================


@router.get("/audit-trail")
def api_list_audit_trail(
    nim: Optional[str] = Query(default=None),
    course_id: Optional[int] = Query(default=None),
    semester_id: Optional[int] = Query(default=None),
    changed_by: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None, description="Tanggal mulai (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(default=None, description="Tanggal selesai (YYYY-MM-DD)"),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    try:
        items = list_audit_trail(
            db,
            nim=nim,
            course_id=course_id,
            semester_id=semester_id,
            changed_by=changed_by,
            search=search,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
        )
    except DomainValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"items": items, "total": len(items)}


@router.get("/audit-trail/student/{nim}")
def api_student_audit_trail(nim: str, db: Session = Depends(get_db)):
    student = db.execute(select(Student).where(Student.nim == nim.strip())).scalar_one_or_none()
    if not student:
        raise HTTPException(
            status_code=404,
            detail=f"Mahasiswa dengan NIM '{nim}' tidak ditemukan.",
        )
    items = list_audit_trail(db, nim=student.nim, limit=500)
    return {
        "student": _serialize_student(student),
        "items": items,
        "total": len(items),
    }
