"""AI Attendance Analyzer Service (Statistical Engine + Optional AI API Enhancement)."""
from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.models.entities import (
    Attendance,
    AttendanceSession,
    AttendanceStatus,
    Course,
    DAY_NAMES_ID,
    Enrollment,
    Schedule,
)

PRESENT_STATUSES = {"hadir", "present", "terlambat", "late"}
ABSENT_STATUSES = {"tidak_hadir", "absent", "alpha", "alpa", "absen", "ditolak"}


class AttendanceAnalyzer:
    """
    Service PBO untuk analisis pola kehadiran mahasiswa dan early warning.
    - Input utama: attendance_records dalam bentuk JSON array
    - Menganalisis persentase kehadiran, mahasiswa <75%, pola hari kuliah,
      pola jam kuliah, kelas dengan absensi tinggi, early warning, dan rekomendasi.
    - Memanfaatkan API AI (Gemini/OpenAI) apabila API key dikonfigurasi,
      serta selalu menyediakan statistical & rule-based fallback yang akurat
      berdasarkan data aktual tanpa mengarang insight.
    """

    MIN_RECORDS_FOR_ANALYSIS = 3

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @staticmethod
    def _normalize_day_name(raw_day: Any) -> str:
        if raw_day is None:
            return "Tidak Diketahui"
        if isinstance(raw_day, int):
            return DAY_NAMES_ID.get(raw_day, str(raw_day))
        text = str(raw_day).strip()
        if text.isdigit():
            return DAY_NAMES_ID.get(int(text), text)
        mapping = {
            "monday": "Senin",
            "tuesday": "Selasa",
            "wednesday": "Rabu",
            "thursday": "Kamis",
            "friday": "Jumat",
            "saturday": "Sabtu",
            "sunday": "Minggu",
            "senin": "Senin",
            "selasa": "Selasa",
            "rabu": "Rabu",
            "kamis": "Kamis",
            "jumat": "Jumat",
            "sabtu": "Sabtu",
            "minggu": "Minggu",
        }
        return mapping.get(text.lower(), text or "Tidak Diketahui")

    @staticmethod
    def _normalize_record(raw: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(raw, dict):
            return None
        nim = str(raw.get("nim") or raw.get("student_nim") or "").strip()
        status_raw = str(raw.get("status") or "").strip().lower()
        if not nim or not status_raw:
            return None

        if status_raw in {"hadir", "present"}:
            norm_status = "hadir"
        elif status_raw in {"terlambat", "late"}:
            norm_status = "terlambat"
        elif status_raw in ABSENT_STATUSES:
            norm_status = "tidak_hadir"
        else:
            return None

        student_name = str(
            raw.get("student_name") or raw.get("nama") or raw.get("name") or f"Mahasiswa {nim}"
        ).strip()
        course_code = str(raw.get("course_code") or raw.get("kode_mk") or "").strip()
        course_name = str(
            raw.get("course_name") or raw.get("mata_kuliah") or raw.get("course") or course_code or "Umum"
        ).strip()
        course_label = f"{course_code} - {course_name}" if course_code and course_code not in course_name else course_name
        day_name = AttendanceAnalyzer._normalize_day_name(
            raw.get("day_of_week") if raw.get("day_of_week") is not None else raw.get("day_name") or raw.get("hari") or raw.get("day")
        )
        start_time = str(
            raw.get("start_time") or raw.get("jam") or raw.get("time") or ""
        ).strip()
        if len(start_time) >= 5:
            start_time = start_time[:5]

        return {
            "nim": nim,
            "student_name": student_name,
            "course_code": course_code or course_label,
            "course_name": course_name,
            "course_label": course_label,
            "day_name": day_name,
            "start_time": start_time or "Tidak Diketahui",
            "status": norm_status,
            "date": str(raw.get("date") or raw.get("session_date") or ""),
        }

    def build_records_from_db(
        self, db: Session, *, course_id: int | None = None
    ) -> list[dict[str, Any]]:
        """Membangun JSON array attendance_records aktual dari database (termasuk ketidakhadiran)."""
        enr_stmt = (
            select(Enrollment)
            .options(joinedload(Enrollment.student), joinedload(Enrollment.course))
            .where(Enrollment.is_active.is_(True))
        )
        if course_id is not None:
            enr_stmt = enr_stmt.where(Enrollment.course_id == course_id)
        enrollments = db.scalars(enr_stmt).all()
        if not enrollments:
            return []

        course_ids = sorted({e.course_id for e in enrollments})
        enrolled_by_course: dict[int, list[Enrollment]] = defaultdict(list)
        for e in enrollments:
            enrolled_by_course[e.course_id].append(e)

        sess_stmt = (
            select(AttendanceSession)
            .join(Schedule, AttendanceSession.schedule_id == Schedule.id)
            .options(joinedload(AttendanceSession.schedule).joinedload(Schedule.course))
            .where(Schedule.course_id.in_(course_ids))
            .order_by(AttendanceSession.session_date.asc(), AttendanceSession.meeting_number.asc())
        )
        sessions = db.scalars(sess_stmt).all()
        if not sessions:
            return []

        session_ids = [s.id for s in sessions]
        att_rows = db.scalars(
            select(Attendance).where(Attendance.session_id.in_(session_ids))
        ).all()
        att_map = {(a.session_id, a.student_id): a.status for a in att_rows}

        records: list[dict[str, Any]] = []
        for sess in sessions:
            sch = sess.schedule
            course = sch.course
            for enr in enrolled_by_course.get(course.id, []):
                status = att_map.get((sess.id, enr.student_id), AttendanceStatus.TIDAK_HADIR.value)
                records.append(
                    {
                        "nim": enr.student.nim,
                        "student_name": enr.student.name,
                        "course_code": course.code,
                        "course_name": course.name,
                        "schedule_id": sch.id,
                        "day_of_week": sch.day_name,
                        "start_time": sch.start_time,
                        "status": status,
                        "date": sess.session_date.isoformat(),
                        "session_identifier": sess.session_identifier,
                    }
                )
        return records

    def analyze(
        self,
        attendance_records: list[dict[str, Any]],
        *,
        min_threshold: float | None = None,
    ) -> dict[str, Any]:
        """
        Menganalisis array data presensi aktual dan menghasilkan structured JSON:
        { insights, warnings, risk_students, attendance_patterns, actions }
        """
        threshold = (
            float(min_threshold)
            if min_threshold is not None
            else self._settings.attendance_min_percentage
        )

        normalized = [
            rec for item in (attendance_records or []) if (rec := self._normalize_record(item)) is not None
        ]

        if len(normalized) < self.MIN_RECORDS_FOR_ANALYSIS:
            return {
                "sufficient_data": False,
                "analysis_mode": "insufficient_data",
                "message": (
                    f"Data presensi belum cukup untuk analisis pola (tersedia {len(normalized)} catatan, "
                    f"dibutuhkan minimal {self.MIN_RECORDS_FOR_ANALYSIS} catatan presensi valid)."
                ),
                "summary": {
                    "total_records": len(normalized),
                    "total_students": len({r["nim"] for r in normalized}),
                    "overall_attendance_percentage": 0.0,
                    "risk_student_count": 0,
                    "threshold_percentage": threshold,
                },
                "insights": [
                    "Analisis belum dapat dilakukan karena jumlah data presensi aktual masih terbatas."
                ],
                "warnings": [],
                "risk_students": [],
                "attendance_patterns": [],
                "actions": [
                    "Kumpulkan minimal 3 catatan presensi pada sesi kuliah terlebih dahulu sebelum menjalankan analisis."
                ],
            }

        # 1. Hitung statistik per mahasiswa (overall & per mata kuliah)
        student_overall: dict[str, dict[str, Any]] = {}
        student_course: dict[tuple[str, str], dict[str, Any]] = {}
        student_day: dict[tuple[str, str], dict[str, Any]] = {}
        day_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "absent": 0, "late": 0})
        time_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "absent": 0, "late": 0})
        course_stats: dict[str, dict[str, Any]] = {}
        course_time_stats: dict[tuple[str, str], dict[str, Any]] = {}

        total_present = 0
        total_late = 0
        total_absent = 0

        for r in normalized:
            nim = r["nim"]
            st = r["status"]
            is_absent = st == "tidak_hadir"
            is_late = st == "terlambat"
            is_present = st == "hadir"

            if is_present:
                total_present += 1
            elif is_late:
                total_late += 1
            else:
                total_absent += 1

            # Student overall
            so = student_overall.setdefault(
                nim,
                {
                    "nim": nim,
                    "student_name": r["student_name"],
                    "total": 0,
                    "hadir": 0,
                    "terlambat": 0,
                    "tidak_hadir": 0,
                },
            )
            so["total"] += 1
            so[st] += 1

            # Student per course
            sc_key = (nim, r["course_label"])
            sc = student_course.setdefault(
                sc_key,
                {
                    "nim": nim,
                    "student_name": r["student_name"],
                    "course_code": r["course_code"],
                    "course_name": r["course_name"],
                    "course_label": r["course_label"],
                    "total": 0,
                    "hadir": 0,
                    "terlambat": 0,
                    "tidak_hadir": 0,
                },
            )
            sc["total"] += 1
            sc[st] += 1

            # Student per day
            if r["day_name"] != "Tidak Diketahui":
                sd_key = (nim, r["day_name"])
                sd = student_day.setdefault(
                    sd_key,
                    {
                        "nim": nim,
                        "student_name": r["student_name"],
                        "day_name": r["day_name"],
                        "total": 0,
                        "absent": 0,
                    },
                )
                sd["total"] += 1
                if is_absent:
                    sd["absent"] += 1

                day_stats[r["day_name"]]["total"] += 1
                if is_absent:
                    day_stats[r["day_name"]]["absent"] += 1
                if is_late:
                    day_stats[r["day_name"]]["late"] += 1

            # Time slot stats
            if r["start_time"] != "Tidak Diketahui":
                time_stats[r["start_time"]]["total"] += 1
                if is_absent:
                    time_stats[r["start_time"]]["absent"] += 1
                if is_late:
                    time_stats[r["start_time"]]["late"] += 1

                ct_key = (r["course_label"], r["start_time"])
                ct = course_time_stats.setdefault(
                    ct_key,
                    {
                        "course_label": r["course_label"],
                        "course_name": r["course_name"],
                        "start_time": r["start_time"],
                        "total": 0,
                        "absent": 0,
                    },
                )
                ct["total"] += 1
                if is_absent:
                    ct["absent"] += 1

            # Course stats
            cs = course_stats.setdefault(
                r["course_label"],
                {
                    "course_code": r["course_code"],
                    "course_name": r["course_name"],
                    "course_label": r["course_label"],
                    "total": 0,
                    "absent": 0,
                    "late": 0,
                },
            )
            cs["total"] += 1
            if is_absent:
                cs["absent"] += 1
            if is_late:
                cs["late"] += 1

        total_records = len(normalized)
        overall_pct = round(((total_present + total_late) / total_records) * 100.0, 2)

        # 2. Identifikasi mahasiswa berisiko (<75%) — per overall dan mata kuliah berisiko
        risk_courses_by_nim: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for sc in student_course.values():
            pct = round(((sc["hadir"] + sc["terlambat"]) / sc["total"]) * 100.0, 2)
            if pct < threshold:
                risk_courses_by_nim[sc["nim"]].append(
                    {
                        "course_code": sc["course_code"],
                        "course_name": sc["course_name"],
                        "attendance_percentage": pct,
                        "absent_count": sc["tidak_hadir"],
                        "total_meetings": sc["total"],
                    }
                )

        risk_students: list[dict[str, Any]] = []
        for nim, so in student_overall.items():
            overall_stu_pct = round(((so["hadir"] + so["terlambat"]) / so["total"]) * 100.0, 2)
            risky_courses = sorted(
                risk_courses_by_nim.get(nim, []), key=lambda x: x["attendance_percentage"]
            )
            if overall_stu_pct < threshold or risky_courses:
                effective_pct = (
                    min(overall_stu_pct, risky_courses[0]["attendance_percentage"])
                    if risky_courses
                    else overall_stu_pct
                )
                risk_level = "kritis" if effective_pct < 60.0 else "peringatan"
                risk_students.append(
                    {
                        "nim": nim,
                        "student_name": so["student_name"],
                        "overall_attendance_percentage": overall_stu_pct,
                        "lowest_course_percentage": effective_pct,
                        "total_meetings": so["total"],
                        "hadir_count": so["hadir"],
                        "terlambat_count": so["terlambat"],
                        "absent_count": so["tidak_hadir"],
                        "risk_level": risk_level,
                        "risky_courses": risky_courses,
                    }
                )

        risk_students.sort(key=lambda s: (s["overall_attendance_percentage"], s["lowest_course_percentage"]))

        # 3. Deteksi pola ketidakhadiran (hari, jam, kelas, dan mahasiswa per hari)
        attendance_patterns: list[dict[str, Any]] = []
        insights: list[str] = []
        warnings: list[str] = []
        actions: list[str] = []

        # Early warning jumlah mahasiswa berisiko
        if risk_students:
            warnings.append(
                f"{len(risk_students)} mahasiswa berisiko tidak memenuhi syarat presensi (<{threshold:.0f}%)."
            )
            insights.append(
                f"Dari {len(student_overall)} mahasiswa yang dianalisis, {len(risk_students)} mahasiswa "
                f"memiliki persentase kehadiran di bawah {threshold:.0f}% pada satu atau lebih mata kuliah."
            )
        else:
            insights.append(
                f"Seluruh {len(student_overall)} mahasiswa saat ini memenuhi ambang kehadiran minimal {threshold:.0f}% "
                f"dengan rata-rata kehadiran keseluruhan {overall_pct:.1f}%."
            )

        # Pola mahasiswa sering absent pada hari tertentu (>=2 kali absen & >=50% absen rate di hari tsb)
        frequent_student_day = []
        for sd in student_day.values():
            if sd["absent"] >= 2:
                abs_rate = round((sd["absent"] / sd["total"]) * 100.0, 1)
                if abs_rate >= 50.0:
                    frequent_student_day.append((abs_rate, sd["absent"], sd))
        frequent_student_day.sort(key=lambda item: (item[0], item[1]), reverse=True)

        for abs_rate, _cnt, sd in frequent_student_day[:5]:
            desc = (
                f"{sd['student_name']} ({sd['nim']}) sering absent pada hari {sd['day_name']} "
                f"({sd['absent']} dari {sd['total']} pertemuan tidak hadir, tingkat absensi {abs_rate:.1f}%)."
            )
            attendance_patterns.append(
                {
                    "type": "student_day_pattern",
                    "nim": sd["nim"],
                    "student_name": sd["student_name"],
                    "day": sd["day_name"],
                    "absent_count": sd["absent"],
                    "total_count": sd["total"],
                    "absence_rate": abs_rate,
                    "description": desc,
                }
            )
            insights.append(desc)

        # Pola hari kuliah dengan tingkat absensi tertinggi
        day_ranking = []
        for d_name, st_dict in day_stats.items():
            if st_dict["total"] >= 3:
                rate = round((st_dict["absent"] / st_dict["total"]) * 100.0, 1)
                day_ranking.append((rate, d_name, st_dict))
        day_ranking.sort(key=lambda x: x[0], reverse=True)
        for rate, d_name, st_dict in day_ranking[:3]:
            if rate >= 20.0:
                desc = (
                    f"Hari {d_name} memiliki tingkat ketidakhadiran sebesar {rate:.1f}% "
                    f"({st_dict['absent']} dari {st_dict['total']} catatan presensi)."
                )
                attendance_patterns.append(
                    {
                        "type": "day_absence_pattern",
                        "day": d_name,
                        "absent_count": st_dict["absent"],
                        "total_count": st_dict["total"],
                        "absence_rate": rate,
                        "description": desc,
                    }
                )
                insights.append(desc)

        # Pola jam kuliah & kelas+jam dengan tingkat absensi tinggi
        ct_ranking = []
        for ct in course_time_stats.values():
            if ct["total"] >= 3:
                rate = round((ct["absent"] / ct["total"]) * 100.0, 1)
                ct_ranking.append((rate, ct))
        ct_ranking.sort(key=lambda x: x[0], reverse=True)

        for rate, ct in ct_ranking[:4]:
            if rate >= 25.0:
                desc = (
                    f"Kelas {ct['course_label']} pada jam {ct['start_time']} memiliki tingkat "
                    f"ketidakhadiran sebesar {rate:.1f}% ({ct['absent']} dari {ct['total']} catatan)."
                )
                attendance_patterns.append(
                    {
                        "type": "class_time_pattern",
                        "course": ct["course_label"],
                        "start_time": ct["start_time"],
                        "absent_count": ct["absent"],
                        "total_count": ct["total"],
                        "absence_rate": rate,
                        "description": desc,
                    }
                )
                insights.append(desc)
                actions.append(
                    f"Evaluasi atau pertimbangkan penjadwalan ulang kelas {ct['course_label']} pada jam {ct['start_time']} "
                    f"(tingkat absensi {rate:.1f}%) serta kirim pengingat H-1."
                )

        # Pola agregat jam kuliah (misal jam 07:00)
        time_ranking = []
        for t_slot, t_dict in time_stats.items():
            if t_dict["total"] >= 3:
                rate = round((t_dict["absent"] / t_dict["total"]) * 100.0, 1)
                time_ranking.append((rate, t_slot, t_dict))
        time_ranking.sort(key=lambda x: x[0], reverse=True)
        for rate, t_slot, t_dict in time_ranking[:2]:
            if rate >= 25.0:
                attendance_patterns.append(
                    {
                        "type": "time_slot_pattern",
                        "start_time": t_slot,
                        "absent_count": t_dict["absent"],
                        "total_count": t_dict["total"],
                        "absence_rate": rate,
                        "description": (
                            f"Sesi kuliah jam {t_slot} mencatat tingkat ketidakhadiran rata-rata {rate:.1f}% "
                            f"({t_dict['absent']} dari {t_dict['total']} catatan)."
                        ),
                    }
                )

        # Identifikasi kelas dengan tingkat absensi tinggi
        high_absence_courses = []
        for cs in course_stats.values():
            if cs["total"] >= 3:
                rate = round((cs["absent"] / cs["total"]) * 100.0, 1)
                if rate >= 25.0:
                    high_absence_courses.append((rate, cs))
        high_absence_courses.sort(key=lambda x: x[0], reverse=True)
        for rate, cs in high_absence_courses:
            warnings.append(
                f"Mata kuliah {cs['course_label']} memiliki tingkat ketidakhadiran tinggi sebesar {rate:.1f}%."
            )

        # Rekomendasi tindakan untuk mahasiswa berisiko
        for stu in risk_students[:6]:
            pct = stu["overall_attendance_percentage"]
            worst_course = stu["risky_courses"][0] if stu["risky_courses"] else None
            if worst_course:
                warnings.append(
                    f"{stu['student_name']} ({stu['nim']}) memiliki kehadiran {worst_course['attendance_percentage']:.1f}% "
                    f"pada {worst_course['course_code']} - {worst_course['course_name']}."
                )
                actions.append(
                    f"Hubungi {stu['student_name']} ({stu['nim']}) untuk konseling akademik "
                    f"(kehadiran keseluruhan {pct:.1f}%, terendah {worst_course['attendance_percentage']:.1f}% di {worst_course['course_code']})."
                )
            else:
                actions.append(
                    f"Hubungi {stu['student_name']} ({stu['nim']}) karena persentase kehadiran hanya {pct:.1f}%."
                )

        if frequent_student_day:
            top_stu = frequent_student_day[0][2]
            actions.append(
                f"Lakukan pemantauan khusus hari {top_stu['day_name']} untuk {top_stu['student_name']} ({top_stu['nim']}) "
                f"yang tercatat sering tidak hadir pada hari tersebut."
            )

        if not actions:
            actions.append(
                "Pertahankan disiplin presensi QR Code saat ini dan lanjutkan pemantauan rutin setiap minggu."
            )

        base_result: dict[str, Any] = {
            "sufficient_data": True,
            "analysis_mode": "statistical_fallback",
            "summary": {
                "total_records": total_records,
                "total_students": len(student_overall),
                "total_courses": len(course_stats),
                "hadir_count": total_present,
                "terlambat_count": total_late,
                "tidak_hadir_count": total_absent,
                "overall_attendance_percentage": overall_pct,
                "risk_student_count": len(risk_students),
                "threshold_percentage": threshold,
            },
            "insights": insights,
            "warnings": warnings,
            "risk_students": risk_students,
            "attendance_patterns": attendance_patterns,
            "actions": actions,
        }

        # Opsional: perkaya narasi menggunakan AI API jika API key dikonfigurasi
        return self._enhance_with_ai_if_configured(base_result)

    def _enhance_with_ai_if_configured(self, stats_result: dict[str, Any]) -> dict[str, Any]:
        """Jika GEMINI_API_KEY atau OPENAI_API_KEY tersedia, susun narasi AI berbasis fakta statistik."""
        if not self._settings.gemini_api_key and not self._settings.openai_api_key:
            return stats_result

        prompt = (
            "Anda adalah asisten analitik akademik perguruan tinggi berbahasa Indonesia. "
            "Berdasarkan data statistik presensi AKTUAL berikut (jangan mengarang angka atau nama baru), "
            "berikan JSON valid dengan dua array string: {\"insights\": [...], \"actions\": [...]}.\n"
            f"Data statistik:\n{json.dumps(stats_result, ensure_ascii=False)}"
        )

        try:
            ai_json: dict[str, Any] | None = None
            if self._settings.gemini_api_key:
                ai_json = self._call_gemini(prompt)
            elif self._settings.openai_api_key:
                ai_json = self._call_openai(prompt)

            if ai_json:
                ai_insights = [str(x).strip() for x in ai_json.get("insights", []) if str(x).strip()]
                ai_actions = [str(x).strip() for x in ai_json.get("actions", []) if str(x).strip()]
                if ai_insights:
                    stats_result["insights"] = ai_insights
                if ai_actions:
                    stats_result["actions"] = ai_actions
                stats_result["analysis_mode"] = "ai_enhanced"
        except Exception:
            # Fallback aman: tetap gunakan hasil analisis statistik akurat
            stats_result["analysis_mode"] = "statistical_fallback"

        return stats_result

    def _call_gemini(self, prompt: str) -> dict[str, Any] | None:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._settings.gemini_model}:generateContent"
        )
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                url,
                params={"key": self._settings.gemini_api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)

    def _call_openai(self, prompt: str) -> dict[str, Any] | None:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self._settings.openai_api_key}"},
                json={
                    "model": self._settings.openai_model,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return json.loads(text)
