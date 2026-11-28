"""Calendar Integration & RFC 5545 iCalendar (.ics) Exporter."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Iterable

from app.algorithms.conflict_detector import normalize_day
from app.models.entities import Schedule

DAY_TO_WEEKDAY_IDX: dict[str, int] = {
    "Senin": 0,
    "Selasa": 1,
    "Rabu": 2,
    "Kamis": 3,
    "Jumat": 4,
    "Sabtu": 5,
    "Minggu": 6,
}

DAY_TO_BYDAY: dict[str, str] = {
    "Senin": "MO",
    "Selasa": "TU",
    "Rabu": "WE",
    "Kamis": "TH",
    "Jumat": "FR",
    "Sabtu": "SA",
    "Minggu": "SU",
}


def _escape_ics_text(value: str) -> str:
    """Escape text fields according to RFC 5545 Section 3.3.11."""
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def _fold_ics_line(line: str, limit: int = 75) -> str:
    """Fold content lines exceeding 75 octets per RFC 5545 Section 3.1."""
    if len(line.encode("utf-8")) <= limit:
        return line
    chunks: list[str] = []
    current = ""
    max_bytes = limit
    for ch in line:
        if len((current + ch).encode("utf-8")) > max_bytes:
            chunks.append(current)
            current = ch
            max_bytes = limit - 1  # account for leading space on continuation lines
        else:
            current += ch
    if current:
        chunks.append(current)
    return "\r\n ".join(chunks)


def _next_date_for_day(day_name: str, reference_date: date) -> date:
    """Compute the upcoming concrete calendar date matching Indonesian day name."""
    target_wd = DAY_TO_WEEKDAY_IDX.get(normalize_day(day_name), 0)
    delta = (target_wd - reference_date.weekday()) % 7
    return reference_date + timedelta(days=delta)


def _format_local_dt(d: date, hhmm: str) -> str:
    hh, mm = hhmm.strip().split(":")
    return f"{d.strftime('%Y%m%d')}T{int(hh):02d}{int(mm):02d}00"


def export_schedules_to_ics(
    schedules: Iterable[Schedule],
    *,
    calendar_name: str = "Jadwal Perkuliahan SiJadwal",
    timezone_name: str = "Asia/Jakarta",
    semester_weeks: int = 16,
    reference_date: date | None = None,
) -> str:
    """Generate a valid RFC 5545 iCalendar (.ics) string for the given schedules."""
    ref_date = reference_date or date.today()
    dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SiJadwal//Academic Scheduling System//ID",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape_ics_text(calendar_name)}",
        f"X-WR-TIMEZONE:{timezone_name}",
        "BEGIN:VTIMEZONE",
        f"TZID:{timezone_name}",
        "BEGIN:STANDARD",
        "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0700",
        "TZOFFSETTO:+0700",
        "TZNAME:WIB",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]

    for sched in schedules:
        norm_day = normalize_day(sched.day)
        ev_date = _next_date_for_day(norm_day, ref_date)
        dtstart = _format_local_dt(ev_date, sched.start_time)
        dtend = _format_local_dt(ev_date, sched.end_time)
        byday = DAY_TO_BYDAY.get(norm_day, "MO")

        course_name = (
            sched.course_class.course_name
            if sched.course_class
            else f"Kelas #{sched.class_id}"
        )
        class_code = (
            sched.course_class.code if sched.course_class else str(sched.class_id)
        )
        enrolled = sched.course_class.enrolled_students if sched.course_class else 0

        room_str = (
            f"{sched.room.code} - {sched.room.name} ({sched.room.building})"
            if sched.room
            else f"Ruang #{sched.room_id}"
        )
        lecturer_name = (
            sched.lecturer.name if sched.lecturer else f"Dosen #{sched.lecturer_id}"
        )

        summary = f"[{class_code}] {course_name}"
        description_lines = [
            f"Mata Kuliah: {course_name}",
            f"Kelas: {class_code} ({enrolled} mahasiswa)",
            f"Dosen: {lecturer_name}",
            f"Ruangan: {room_str}",
            f"Jadwal: {norm_day}, {sched.start_time} - {sched.end_time} WIB",
        ]
        if sched.notes:
            description_lines.append(f"Catatan: {sched.notes}")

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:schedule-{sched.id}@sijadwal.kampus.ac.id",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART;TZID={timezone_name}:{dtstart}",
                f"DTEND;TZID={timezone_name}:{dtend}",
                f"RRULE:FREQ=WEEKLY;COUNT={semester_weeks};BYDAY={byday}",
                f"SUMMARY:{_escape_ics_text(summary)}",
                f"LOCATION:{_escape_ics_text(room_str)}",
                f"DESCRIPTION:{_escape_ics_text(chr(10).join(description_lines))}",
                "STATUS:CONFIRMED",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    folded = [_fold_ics_line(line) for line in lines]
    return "\r\n".join(folded) + "\r\n"
