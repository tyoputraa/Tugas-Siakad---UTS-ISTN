"""Web page routes (Jinja2) untuk seluruh 8 halaman Dashboard Akademik + Login + Print Transkrip."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes import get_current_actor
from app.core.academic_rules import get_academic_rules_summary
from app.core.config import settings
from app.db.database import get_db
from app.db.models import Course, Semester, Student
from app.services.gpa_calculator import get_transcript

router = APIRouter(tags=["Web UI"])
templates = Jinja2Templates(directory=str(settings.TEMPLATES_DIR))


def _base_context(request: Request, active_page: str, page_title: str, page_subtitle: str = "") -> dict:
    return {
        "request": request,
        "active_page": active_page,
        "page_title": page_title,
        "page_subtitle": page_subtitle,
        "app_name": settings.APP_NAME,
        "university_name": settings.UNIVERSITY_NAME,
        "actor": get_current_actor(request),
        "rules": get_academic_rules_summary(),
    }


@router.get("/login", response_class=HTMLResponse)
def page_login(request: Request):
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "app_name": settings.APP_NAME,
            "university_name": settings.UNIVERSITY_NAME,
            "actor": get_current_actor(request),
        },
    )


@router.get("/", response_class=HTMLResponse)
def page_dashboard(request: Request):
    ctx = _base_context(
        request,
        active_page="dashboard",
        page_title="Dashboard Akademik",
        page_subtitle="Ringkasan nilai, performa IPK mahasiswa, dan aktivitas perubahan nilai terbaru",
    )
    return templates.TemplateResponse(request, "dashboard.html", ctx)


@router.get("/mahasiswa", response_class=HTMLResponse)
def page_students(request: Request):
    ctx = _base_context(
        request,
        active_page="students",
        page_title="Data Mahasiswa",
        page_subtitle="Kelola biodata mahasiswa, pantau total SKS lulus, IPK otomatis, dan predikat",
    )
    return templates.TemplateResponse(request, "students.html", ctx)


@router.get("/mata-kuliah", response_class=HTMLResponse)
def page_courses(request: Request):
    ctx = _base_context(
        request,
        active_page="courses",
        page_title="Data Mata Kuliah & Semester",
        page_subtitle="Kelola kurikulum mata kuliah, bobot SKS, dan periode semester akademik",
    )
    return templates.TemplateResponse(request, "courses.html", ctx)


@router.get("/input-nilai", response_class=HTMLResponse)
def page_input_grade(request: Request, nim: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    students = list(db.execute(select(Student).order_by(Student.nim.asc())).scalars().all())
    courses = list(db.execute(select(Course).order_by(Course.code.asc())).scalars().all())
    semesters = list(
        db.execute(select(Semester).order_by(Semester.semester_order.desc())).scalars().all()
    )
    ctx = _base_context(
        request,
        active_page="input_grade",
        page_title="Input Nilai Mahasiswa",
        page_subtitle="Input nilai huruf berdasarkan NIM dengan validasi presensi minimal 75% dan update IPK otomatis",
    )
    ctx.update(
        {
            "students": students,
            "courses": courses,
            "semesters": semesters,
            "selected_nim": nim or "",
        }
    )
    return templates.TemplateResponse(request, "input_grade.html", ctx)


@router.get("/daftar-nilai", response_class=HTMLResponse)
def page_grades(request: Request, nim: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    students = list(db.execute(select(Student).order_by(Student.nim.asc())).scalars().all())
    courses = list(db.execute(select(Course).order_by(Course.code.asc())).scalars().all())
    semesters = list(
        db.execute(select(Semester).order_by(Semester.semester_order.desc())).scalars().all()
    )
    ctx = _base_context(
        request,
        active_page="grades",
        page_title="Daftar Nilai Mahasiswa",
        page_subtitle="Cari, filter, dan ubah nilai mahasiswa dengan pencatatan audit trail otomatis",
    )
    ctx.update(
        {
            "students": students,
            "courses": courses,
            "semesters": semesters,
            "selected_nim": nim or "",
        }
    )
    return templates.TemplateResponse(request, "grades.html", ctx)


@router.get("/kalkulator-ipk", response_class=HTMLResponse)
def page_gpa_calculator(
    request: Request, nim: Optional[str] = Query(default=None), db: Session = Depends(get_db)
):
    students = list(db.execute(select(Student).order_by(Student.nim.asc())).scalars().all())
    semesters = list(
        db.execute(select(Semester).order_by(Semester.semester_order.asc())).scalars().all()
    )
    ctx = _base_context(
        request,
        active_page="gpa_calculator",
        page_title="Perhitungan IPS & IPK",
        page_subtitle="Simulasi dan verifikasi perhitungan IPS per semester serta IPK kumulatif (nilai tertinggi MK ulang)",
    )
    ctx.update(
        {
            "students": students,
            "semesters": semesters,
            "selected_nim": nim or (students[0].nim if students else ""),
        }
    )
    return templates.TemplateResponse(request, "gpa_calculator.html", ctx)


@router.get("/transkrip", response_class=HTMLResponse)
def page_transcript(
    request: Request, nim: Optional[str] = Query(default=None), db: Session = Depends(get_db)
):
    students = list(db.execute(select(Student).order_by(Student.nim.asc())).scalars().all())
    chosen_nim = nim or (students[0].nim if students else "")
    transcript_data = None
    if chosen_nim:
        try:
            transcript_data = get_transcript(chosen_nim, db=db)
        except ValueError:
            transcript_data = None

    ctx = _base_context(
        request,
        active_page="transcript",
        page_title="Transkrip Akademik",
        page_subtitle="Pratinjau dokumen transkrip resmi mahasiswa dan unduh dalam format PDF",
    )
    ctx.update(
        {
            "students": students,
            "selected_nim": chosen_nim,
            "transcript": transcript_data,
        }
    )
    return templates.TemplateResponse(request, "transcript.html", ctx)


@router.get("/transkrip/{nim}/print", response_class=HTMLResponse)
def page_transcript_print(request: Request, nim: str, db: Session = Depends(get_db)):
    """Template HTML+CSS dinamis mandiri untuk pratinjau cetak formal transkrip akademik."""
    try:
        transcript_data = get_transcript(nim, db=db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return templates.TemplateResponse(
        request,
        "transcript_pdf.html",
        {
            "transcript": transcript_data,
            "standalone": True,
        },
    )


@router.get("/audit-trail", response_class=HTMLResponse)
def page_audit_trail(
    request: Request, nim: Optional[str] = Query(default=None), db: Session = Depends(get_db)
):
    students = list(db.execute(select(Student).order_by(Student.nim.asc())).scalars().all())
    courses = list(db.execute(select(Course).order_by(Course.code.asc())).scalars().all())
    semesters = list(
        db.execute(select(Semester).order_by(Semester.semester_order.desc())).scalars().all()
    )
    ctx = _base_context(
        request,
        active_page="audit_trail",
        page_title="Riwayat Perubahan Nilai (Audit Trail)",
        page_subtitle="Log permanen setiap perubahan nilai yang dicatat otomatis melalui SQLite database trigger",
    )
    ctx.update(
        {
            "students": students,
            "courses": courses,
            "semesters": semesters,
            "selected_nim": nim or "",
        }
    )
    return templates.TemplateResponse(request, "audit_trail.html", ctx)
