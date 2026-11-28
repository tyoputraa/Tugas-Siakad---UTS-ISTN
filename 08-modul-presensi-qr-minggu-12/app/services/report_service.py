"""Attendance Report & Excel Export Service (PBO)."""
from __future__ import annotations

import io
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.exceptions import ScheduleNotFoundError
from app.models.entities import (
    Attendance,
    AttendanceSession,
    AttendanceStatus,
    Course,
    Enrollment,
    Lecturer,
    ScanAuditLog,
    Schedule,
    Student,
)


class AttendanceReportService:
    """
    Service PBO untuk menyusun laporan presensi akurat dan ekspor Microsoft Excel (.xlsx):
    - Laporan kehadiran per mahasiswa per mata kuliah
    - Laporan per mata kuliah beserta daftar mahasiswa di bawah 75% (warning)
    - Ekspor Excel rapi dengan multi-sheet, header jelas, dan styling profesional
    - Ringkasan KPI Dashboard dosen
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @property
    def min_percentage(self) -> float:
        return self._settings.attendance_min_percentage

    def _compute_course_session_map(
        self, db: Session, course_ids: list[int] | None = None
    ) -> dict[int, list[AttendanceSession]]:
        stmt = (
            select(AttendanceSession)
            .join(Schedule, AttendanceSession.schedule_id == Schedule.id)
            .options(joinedload(AttendanceSession.schedule))
            .order_by(AttendanceSession.session_date.asc(), AttendanceSession.meeting_number.asc())
        )
        if course_ids:
            stmt = stmt.where(Schedule.course_id.in_(course_ids))

        sessions = db.scalars(stmt).all()
        by_course: dict[int, list[AttendanceSession]] = defaultdict(list)
        for sess in sessions:
            by_course[sess.schedule.course_id].append(sess)
        return by_course

    def get_student_reports(
        self,
        db: Session,
        *,
        nim: str | None = None,
        course_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Laporan presensi per mahasiswa per mata kuliah."""
        stmt = (
            select(Enrollment)
            .options(
                joinedload(Enrollment.student),
                joinedload(Enrollment.course).joinedload(Course.lecturer),
            )
            .where(Enrollment.is_active.is_(True))
        )
        if nim:
            stmt = stmt.join(Student, Enrollment.student_id == Student.id).where(
                Student.nim == nim.strip()
            )
        if course_id is not None:
            stmt = stmt.where(Enrollment.course_id == course_id)

        enrollments = db.scalars(stmt).all()
        if not enrollments:
            return []

        course_ids = sorted({e.course_id for e in enrollments})
        student_ids = sorted({e.student_id for e in enrollments})
        sessions_by_course = self._compute_course_session_map(db, course_ids)

        all_session_ids = [s.id for sess_list in sessions_by_course.values() for s in sess_list]
        att_lookup: dict[tuple[int, int], str] = {}
        if all_session_ids:
            att_rows = db.scalars(
                select(Attendance).where(
                    Attendance.session_id.in_(all_session_ids),
                    Attendance.student_id.in_(student_ids),
                )
            ).all()
            for att in att_rows:
                att_lookup[(att.session_id, att.student_id)] = att.status

        rows: list[dict[str, Any]] = []
        for enr in enrollments:
            course_sessions = sessions_by_course.get(enr.course_id, [])
            total_meetings = len(course_sessions)
            hadir_count = 0
            terlambat_count = 0
            tidak_hadir_count = 0

            for sess in course_sessions:
                st = att_lookup.get((sess.id, enr.student_id))
                if st == AttendanceStatus.HADIR.value:
                    hadir_count += 1
                elif st == AttendanceStatus.TERLAMBAT.value:
                    terlambat_count += 1
                else:
                    # Termasuk status tidak_hadir eksplisit maupun belum/tidak scan pada sesi yang berlangsung
                    tidak_hadir_count += 1

            attended_count = hadir_count + terlambat_count
            percentage = (
                round((attended_count / total_meetings) * 100.0, 2) if total_meetings > 0 else 0.0
            )
            is_warning = total_meetings > 0 and percentage < self.min_percentage
            warning_msg = (
                f"Peringatan: Kehadiran {percentage:.1f}% berada di bawah batas minimal {self.min_percentage:.0f}%."
                if is_warning
                else None
            )

            rows.append(
                {
                    "student_id": enr.student.id,
                    "nim": enr.student.nim,
                    "student_name": enr.student.name,
                    "program_studi": enr.student.program_studi,
                    "course_id": enr.course.id,
                    "course_code": enr.course.code,
                    "course_name": enr.course.name,
                    "lecturer_name": enr.course.lecturer.name,
                    "total_meetings": total_meetings,
                    "hadir_count": hadir_count,
                    "terlambat_count": terlambat_count,
                    "tidak_hadir_count": tidak_hadir_count,
                    "attended_count": attended_count,
                    "attendance_percentage": percentage,
                    "is_warning": is_warning,
                    "warning_message": warning_msg,
                }
            )

        rows.sort(key=lambda item: (item["course_code"], item["nim"]))
        return rows

    def get_course_report(self, db: Session, course_id: int) -> dict[str, Any]:
        """Laporan presensi per mata kuliah lengkap dengan daftar mahasiswa <75%."""
        course = db.scalar(
            select(Course)
            .options(joinedload(Course.lecturer), joinedload(Course.schedules))
            .where(Course.id == course_id)
        )
        if course is None:
            raise ScheduleNotFoundError(f"Mata kuliah dengan ID {course_id} tidak ditemukan.")

        student_rows = self.get_student_reports(db, course_id=course_id)
        sessions = self._compute_course_session_map(db, [course_id]).get(course_id, [])
        total_meetings = len(sessions)

        avg_percentage = (
            round(
                sum(r["attendance_percentage"] for r in student_rows) / len(student_rows),
                2,
            )
            if student_rows
            else 0.0
        )
        below_threshold = [r for r in student_rows if r["is_warning"]]

        primary_schedule = course.schedules[0] if course.schedules else None

        return {
            "course_id": course.id,
            "course_code": course.code,
            "course_name": course.name,
            "sks": course.sks,
            "semester": course.semester,
            "lecturer_name": course.lecturer.name,
            "schedule_summary": (
                f"{primary_schedule.day_name}, {primary_schedule.time_range} ({primary_schedule.room})"
                if primary_schedule
                else "-"
            ),
            "total_meetings": total_meetings,
            "total_students": len(student_rows),
            "average_attendance_percentage": avg_percentage,
            "below_threshold_count": len(below_threshold),
            "min_threshold_percentage": self.min_percentage,
            "students": student_rows,
            "below_threshold_students": below_threshold,
        }

    def get_all_course_reports(self, db: Session) -> list[dict[str, Any]]:
        """Mengambil laporan seluruh mata kuliah."""
        courses = db.scalars(select(Course).order_by(Course.code.asc())).all()
        return [self.get_course_report(db, c.id) for c in courses]

    def export_to_excel(self, db: Session, course_id: int | None = None) -> tuple[bytes, str]:
        """
        Mengekspor laporan presensi ke file Excel (.xlsx) yang rapi, terformat,
        dan konsisten dengan laporan aplikasi.
        """
        if course_id is not None:
            course_reports = [self.get_course_report(db, course_id)]
            student_rows = course_reports[0]["students"]
            file_slug = course_reports[0]["course_code"]
        else:
            course_reports = self.get_all_course_reports(db)
            student_rows = self.get_student_reports(db)
            file_slug = "SEMUA_MATA_KULIAH"

        wb = Workbook()

        # Gaya visual konsisten
        navy_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
        sub_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        warn_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
        ok_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")

        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        title_font = Font(name="Calibri", size=14, bold=True, color="0F172A")
        bold_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
        regular_font = Font(name="Calibri", size=10, color="1E293B")
        warn_font = Font(name="Calibri", size=10, bold=True, color="991B1B")
        ok_font = Font(name="Calibri", size=10, bold=True, color="166534")

        thin_side = Side(style="thin", color="CBD5E1")
        border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        # ---- SHEET 1: Laporan Kehadiran Mahasiswa ----
        ws_main = wb.active
        ws_main.title = "Laporan Kehadiran"

        exported_at = datetime.now(self._settings.timezone).strftime("%d-%m-%Y %H:%M WIB")
        ws_main["A1"] = "LAPORAN PRESENSI MAHASISWA BERBASIS QR CODE"
        ws_main["A1"].font = title_font
        ws_main.merge_cells("A1:K1")

        scope_label = (
            f"{course_reports[0]['course_code']} - {course_reports[0]['course_name']}"
            if course_id is not None
            else "Seluruh Mata Kuliah"
        )
        ws_main["A2"] = f"Cakupan: {scope_label}   |   Diekspor: {exported_at}   |   Batas Minimum: {self.min_percentage:.0f}%"
        ws_main["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")
        ws_main.merge_cells("A2:K2")

        headers_main = [
            "No",
            "NIM",
            "Nama Mahasiswa",
            "Kode MK",
            "Mata Kuliah",
            "Total Pertemuan",
            "Hadir",
            "Terlambat",
            "Tidak Hadir",
            "Persentase (%)",
            "Status Kehadiran",
        ]
        header_row_idx = 4
        for col_idx, text in enumerate(headers_main, start=1):
            cell = ws_main.cell(row=header_row_idx, column=col_idx, value=text)
            cell.font = header_font
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = border
        ws_main.row_dimensions[header_row_idx].height = 24

        for idx, row in enumerate(student_rows, start=1):
            r_num = header_row_idx + idx
            values = [
                idx,
                row["nim"],
                row["student_name"],
                row["course_code"],
                row["course_name"],
                row["total_meetings"],
                row["hadir_count"],
                row["terlambat_count"],
                row["tidak_hadir_count"],
                row["attendance_percentage"],
                "WARNING (<75%)" if row["is_warning"] else "MEMENUHI SYARAT",
            ]
            for c_idx, val in enumerate(values, start=1):
                cell = ws_main.cell(row=r_num, column=c_idx, value=val)
                cell.border = border
                cell.font = regular_font
                if row["is_warning"]:
                    cell.fill = warn_fill
                    if c_idx in (10, 11):
                        cell.font = warn_font
                else:
                    if idx % 2 == 0:
                        cell.fill = zebra_fill
                    if c_idx == 11:
                        cell.fill = ok_fill
                        cell.font = ok_font

                if c_idx in (1, 2, 4, 6, 7, 8, 9, 10, 11):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

                if c_idx == 10:
                    cell.number_format = "0.00"

        ws_main.freeze_panes = "A5"
        self._auto_fit_columns(ws_main, min_width=10, max_width=36)

        # ---- SHEET 2: Ringkasan per Mata Kuliah ----
        ws_summary = wb.create_sheet(title="Ringkasan Mata Kuliah")
        ws_summary["A1"] = "RINGKASAN KEHADIRAN PER MATA KULIAH"
        ws_summary["A1"].font = title_font
        ws_summary.merge_cells("A1:I1")

        headers_sum = [
            "Kode MK",
            "Nama Mata Kuliah",
            "Dosen Pengampu",
            "Jadwal",
            "Total Pertemuan",
            "Jumlah Mahasiswa",
            "Rata-rata Kehadiran (%)",
            "Mahasiswa <75%",
            "Daftar NIM Berisiko",
        ]
        for col_idx, text in enumerate(headers_sum, start=1):
            cell = ws_summary.cell(row=3, column=col_idx, value=text)
            cell.font = header_font
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = border
        ws_summary.row_dimensions[3].height = 24

        for idx, crep in enumerate(course_reports, start=1):
            r_num = 3 + idx
            risk_nims = ", ".join(
                f"{s['nim']} ({s['attendance_percentage']:.0f}%)"
                for s in crep["below_threshold_students"]
            ) or "-"
            vals = [
                crep["course_code"],
                crep["course_name"],
                crep["lecturer_name"],
                crep["schedule_summary"],
                crep["total_meetings"],
                crep["total_students"],
                crep["average_attendance_percentage"],
                crep["below_threshold_count"],
                risk_nims,
            ]
            for c_idx, val in enumerate(vals, start=1):
                cell = ws_summary.cell(row=r_num, column=c_idx, value=val)
                cell.border = border
                cell.font = bold_font if c_idx == 1 else regular_font
                if idx % 2 == 0:
                    cell.fill = zebra_fill
                if c_idx in (1, 5, 6, 7, 8):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
                if c_idx == 7:
                    cell.number_format = "0.00"
                if c_idx == 8 and crep["below_threshold_count"] > 0:
                    cell.fill = warn_fill
                    cell.font = warn_font

        ws_summary.freeze_panes = "A4"
        self._auto_fit_columns(ws_summary, min_width=12, max_width=44)

        # ---- SHEET 3: Detail Log Presensi ----
        ws_detail = wb.create_sheet(title="Detail Log Presensi")
        ws_detail["A1"] = "DETAIL CATATAN PRESENSI PER PERTEMUAN"
        ws_detail["A1"].font = title_font
        ws_detail.merge_cells("A1:I1")

        detail_stmt = (
            select(Attendance)
            .join(Schedule, Attendance.schedule_id == Schedule.id)
            .options(
                joinedload(Attendance.student),
                joinedload(Attendance.schedule).joinedload(Schedule.course),
                joinedload(Attendance.session),
            )
            .order_by(Attendance.scanned_at.desc())
        )
        if course_id is not None:
            detail_stmt = detail_stmt.where(Schedule.course_id == course_id)
        detail_records = db.scalars(detail_stmt).all()

        headers_det = [
            "ID",
            "Tanggal",
            "Pertemuan",
            "Sesi",
            "Kode MK",
            "NIM",
            "Nama Mahasiswa",
            "Waktu Scan (WIB)",
            "Status",
        ]
        for col_idx, text in enumerate(headers_det, start=1):
            cell = ws_detail.cell(row=3, column=col_idx, value=text)
            cell.font = header_font
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border
        ws_detail.row_dimensions[3].height = 22

        for idx, rec in enumerate(detail_records, start=1):
            r_num = 3 + idx
            scanned_utc = (
                rec.scanned_at.replace(tzinfo=timezone.utc)
                if rec.scanned_at.tzinfo is None
                else rec.scanned_at.astimezone(timezone.utc)
            )
            scanned_local = scanned_utc.astimezone(self._settings.timezone).strftime("%d-%m-%Y %H:%M:%S")
            vals = [
                rec.id,
                rec.session.session_date.isoformat(),
                f"P{rec.session.meeting_number:02d}",
                rec.session_identifier,
                rec.schedule.course.code,
                rec.student_nim,
                rec.student.name,
                scanned_local,
                rec.status.upper(),
            ]
            for c_idx, val in enumerate(vals, start=1):
                cell = ws_detail.cell(row=r_num, column=c_idx, value=val)
                cell.border = border
                cell.font = regular_font
                if idx % 2 == 0:
                    cell.fill = sub_fill if c_idx == 1 else zebra_fill
                if c_idx in (1, 2, 3, 5, 6, 8, 9):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                if c_idx == 9:
                    if rec.status == AttendanceStatus.TIDAK_HADIR.value:
                        cell.fill = warn_fill
                        cell.font = warn_font
                    elif rec.status == AttendanceStatus.HADIR.value:
                        cell.fill = ok_fill
                        cell.font = ok_font

        ws_detail.freeze_panes = "A4"
        self._auto_fit_columns(ws_detail, min_width=10, max_width=34)

        output = io.BytesIO()
        wb.save(output)
        stamp = datetime.now(self._settings.timezone).strftime("%Y%m%d_%H%M")
        filename = f"Laporan_Presensi_{file_slug}_{stamp}.xlsx"
        return output.getvalue(), filename

    @staticmethod
    def _auto_fit_columns(ws, min_width: int = 10, max_width: int = 40) -> None:
        for col in ws.columns:
            col_idx = col[0].column
            max_len = 0
            for cell in col:
                if cell.row <= 2:
                    continue
                val_str = str(cell.value or "")
                max_len = max(max_len, len(val_str))
            ws.column_dimensions[get_column_letter(col_idx)].width = max(
                min_width, min(max_width, max_len + 4)
            )

    def get_dashboard_summary(self, db: Session) -> dict[str, Any]:
        """Menghasilkan ringkasan real-time untuk Dashboard Dosen."""
        now_utc = datetime.now(timezone.utc)
        now_local = now_utc.astimezone(self._settings.timezone)

        total_students = db.scalar(select(func.count(Student.id))) or 0
        total_lecturers = db.scalar(select(func.count(Lecturer.id))) or 0
        total_courses = db.scalar(select(func.count(Course.id))) or 0
        total_schedules = db.scalar(select(func.count(Schedule.id))) or 0
        total_sessions = db.scalar(select(func.count(AttendanceSession.id))) or 0

        schedules = db.scalars(
            select(Schedule)
            .options(joinedload(Schedule.course).joinedload(Course.lecturer))
            .order_by(Schedule.day_of_week.asc(), Schedule.start_time.asc())
        ).all()

        today_schedules = [
            {
                "id": s.id,
                "course_id": s.course.id,
                "course_code": s.course.code,
                "course_name": s.course.name,
                "class_name": s.class_name,
                "lecturer_name": s.course.lecturer.name,
                "day_name": s.day_name,
                "time_range": s.time_range,
                "room": s.room,
                "is_today": True,
            }
            for s in schedules
            if s.is_scheduled_on(now_local)
        ]

        active_sessions = db.scalars(
            select(AttendanceSession)
            .options(joinedload(AttendanceSession.schedule).joinedload(Schedule.course))
            .where(AttendanceSession.is_active.is_(True))
            .order_by(AttendanceSession.qr_generated_at.desc())
        ).all()

        live_sessions = []
        for sess in active_sessions:
            if not sess.is_qr_expired(now_utc):
                live_sessions.append(
                    {
                        "session_identifier": sess.session_identifier,
                        "schedule_id": sess.schedule_id,
                        "course_code": sess.schedule.course.code,
                        "course_name": sess.schedule.course.name,
                        "meeting_number": sess.meeting_number,
                        "expires_at": sess.qr_expires_at.isoformat(),
                    }
                )

        course_reports = self.get_all_course_reports(db)
        all_student_rows = self.get_student_reports(db)
        at_risk_nims = {r["nim"] for r in all_student_rows if r["is_warning"]}
        overall_avg = (
            round(
                sum(r["attendance_percentage"] for r in all_student_rows) / len(all_student_rows),
                2,
            )
            if all_student_rows
            else 0.0
        )

        recent_logs = db.scalars(
            select(ScanAuditLog).order_by(ScanAuditLog.created_at.desc()).limit(10)
        ).all()

        return {
            "server_time_wib": now_local.strftime("%d %b %Y, %H:%M WIB"),
            "today_day_name": {
                0: "Senin",
                1: "Selasa",
                2: "Rabu",
                3: "Kamis",
                4: "Jumat",
                5: "Sabtu",
                6: "Minggu",
            }[now_local.weekday()],
            "kpis": {
                "total_students": total_students,
                "total_lecturers": total_lecturers,
                "total_courses": total_courses,
                "total_schedules": total_schedules,
                "total_sessions": total_sessions,
                "today_schedule_count": len(today_schedules),
                "active_qr_sessions": len(live_sessions),
                "at_risk_students_count": len(at_risk_nims),
                "overall_attendance_percentage": overall_avg,
            },
            "today_schedules": today_schedules,
            "live_sessions": live_sessions,
            "course_overview": [
                {
                    "course_id": c["course_id"],
                    "course_code": c["course_code"],
                    "course_name": c["course_name"],
                    "lecturer_name": c["lecturer_name"],
                    "total_meetings": c["total_meetings"],
                    "total_students": c["total_students"],
                    "average_attendance_percentage": c["average_attendance_percentage"],
                    "below_threshold_count": c["below_threshold_count"],
                }
                for c in course_reports
            ],
            "recent_audit_logs": [
                {
                    "id": log.id,
                    "nim": log.nim,
                    "schedule_id": log.schedule_id,
                    "session_identifier": log.session_identifier,
                    "outcome_status": log.outcome_status,
                    "error_code": log.error_code,
                    "message": log.message,
                    "created_at": log.created_at.isoformat(),
                }
                for log in recent_logs
            ],
        }
