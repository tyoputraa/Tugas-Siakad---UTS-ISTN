"""AI-Powered Rescheduling Service: Prompt Step 3, `saring_saran` Conflict Validator, External LLM + CSP Heuristic Fallback."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Iterable
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.algorithms.conflict_detector import (
    VALID_DAYS,
    ScheduleSlot,
    detect_schedule_conflict,
    minutes_to_time,
    normalize_day,
    normalize_schedule_slot,
    time_to_minutes,
)
from app.config import settings
from app.exceptions import ResourceNotFoundError
from app.models.entities import AiLog, KrsDetail, Room, Schedule
from app.services.scheduling_service import SchedulingService

# Standard academic time blocks prioritized from morning to afternoon
PREFERRED_START_MINUTES = [
    450,  # 07:30
    480,  # 08:00
    540,  # 09:00
    600,  # 10:00
    660,  # 11:00
    780,  # 13:00
    840,  # 14:00
    900,  # 15:00
    960,  # 16:00
]


def _count_student_disruptions(
    day: str,
    start_min: int,
    end_min: int,
    student_busy_map: dict[str, list[tuple[int, int, set[int]]]],
) -> int:
    impacted_ids: set[int] = set()
    for o_start, o_end, s_ids in student_busy_map.get(day, []):
        if start_min < o_end and o_start < end_min:
            impacted_ids.update(s_ids)
    return len(impacted_ids)


def build_step3_prompt(
    *,
    target_schedule: Schedule,
    available_slots: list[dict[str, Any]],
    rooms: list[Room],
    lecturer_slots: list[ScheduleSlot],
    enrolled_student_count: int,
) -> str:
    """Build Prompt Step 3 (PDF Tugas Minggu 8) for AI Scheduling Assistant."""
    course_name = target_schedule.course_class.course_name
    class_code = target_schedule.course_class.code
    lecturer_name = target_schedule.lecturer.name

    eligible_rooms_str = ", ".join(
        f"{r.code} ({r.name}, kapasitas {r.capacity})"
        for r in rooms
        if r.capacity >= enrolled_student_count
    ) or "(tidak ada ruangan memenuhi kapasitas)"

    lecturer_sched_str = (
        "; ".join(
            f"{s.day} {s.start_time}-{s.end_time} ({s.room_name})"
            for s in lecturer_slots
        )
        or "tidak ada jadwal lain"
    )

    slots_preview = [
        {
            "hari": s["hari"],
            "jam": f"{s['jam_mulai']}-{s['jam_selesai']}",
            "ruangan": s["ruangan"],
            "kapasitas": s.get("room_capacity"),
        }
        for s in available_slots[:12]
    ]

    return (
        "Anda adalah scheduling assistant. Diberikan:\n"
        f"- Jadwal bentrok: {course_name} ({class_code}) — "
        f"{target_schedule.day} {target_schedule.start_time}-{target_schedule.end_time}, "
        f"Ruang {target_schedule.room.code}, {enrolled_student_count} mhs\n"
        f"- Dosen pengampu: {lecturer_name}\n"
        f"- Jadwal dosen lainnya: {lecturer_sched_str}\n"
        f"- Ruangan kapasitas cukup: {eligible_rooms_str}\n"
        f"- Available slots: {json.dumps(slots_preview, ensure_ascii=False)}\n\n"
        "Rekomendasikan tepat 3 alternatif jadwal dalam format JSON array valid:\n"
        '[{"hari": "Selasa", "jam_mulai": "09:00", "jam_selesai": "11:00", "ruangan": "A102", "reason": "..."}]\n'
        "Syarat wajib:\n"
        "1. Kapasitas ruangan harus mencukupi jumlah mahasiswa.\n"
        "2. Tidak boleh bentrok dengan jadwal dosen.\n"
        "3. Tidak boleh bentrok dengan jadwal ruangan.\n"
        "4. Meminimalkan perubahan/gangguan jadwal mahasiswa (prioritas pagi/siang)."
    )


def saring_saran(
    candidates: Iterable[dict[str, Any]],
    *,
    target_schedule: Schedule,
    all_other_slots: list[ScheduleSlot],
    rooms: list[Room],
    student_busy_map: dict[str, list[tuple[int, int, set[int]]]] | None = None,
    max_results: int = 3,
) -> dict[str, Any]:
    """Fungsi `saring_saran` (Bagian 5B): menyaring & memvalidasi seluruh rekomendasi AI
    menggunakan conflict detection Minggu 7 (`detect_schedule_conflict`) dan capacity check.

    Menolak rekomendasi yang:
    - Bentrok ruangan (`room_conflict`)
    - Bentrok dosen (`lecturer_conflict`)
    - Bentrok waktu kelas (`time_overlap`)
    - Kapasitas ruangan tidak mencukupi
    - Hari atau jam mulai/selesai tidak valid
    - Ruangan tidak tersedia di database

    Tidak pernah membuat alternatif palsu jika kandidat valid kurang dari 3.
    """
    rooms_by_code = {r.code.upper(): r for r in rooms}
    rooms_by_id = {r.id: r for r in rooms}
    busy_map = student_busy_map or {}
    enrolled = target_schedule.course_class.enrolled_students

    validated: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    accepted_keys: set[tuple[str, str, str, str]] = set()

    for cand in candidates:
        if not isinstance(cand, dict):
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": "Format kandidat bukan objek JSON yang valid.",
                }
            )
            continue

        raw_day = str(cand.get("hari", cand.get("day", ""))).strip()
        day = normalize_day(raw_day)
        if day not in VALID_DAYS:
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": f"Hari tidak valid: '{raw_day}'.",
                }
            )
            continue

        jam_mulai = str(cand.get("jam_mulai", cand.get("start_time", ""))).strip()
        jam_selesai = str(cand.get("jam_selesai", cand.get("end_time", ""))).strip()

        if (not jam_mulai or not jam_selesai) and cand.get("jam"):
            parts = [p.strip() for p in str(cand["jam"]).split("-")]
            if len(parts) == 2:
                jam_mulai, jam_selesai = parts[0], parts[1]

        try:
            start_min = time_to_minutes(jam_mulai)
            end_min = time_to_minutes(jam_selesai)
        except ValueError as exc:
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": f"Format jam tidak valid: {exc}",
                }
            )
            continue

        if start_min >= end_min:
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": (
                        f"Jam mulai ({jam_mulai}) tidak valid karena >= jam selesai ({jam_selesai})."
                    ),
                }
            )
            continue

        # Resolve room
        room: Room | None = None
        if cand.get("room_id") is not None:
            try:
                room = rooms_by_id.get(int(cand["room_id"]))
            except (TypeError, ValueError):
                room = None
        if room is None:
            ruangan_key = str(cand.get("ruangan", cand.get("room_code", ""))).strip()
            room = rooms_by_code.get(ruangan_key.upper())
        if room is None:
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": (
                        f"Ruangan tidak ditemukan di database: '{cand.get('ruangan')}'."
                    ),
                }
            )
            continue

        # Check 1: Capacity check
        if enrolled > room.capacity:
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": (
                        f"Kapasitas ruangan {room.code} ({room.capacity}) tidak mencukupi "
                        f"untuk {enrolled} mahasiswa."
                    ),
                }
            )
            continue

        # Check 2: Minggu 7 Conflict Detection Algorithm (Sweep Line)
        cand_id = "__saring_saran_candidate__"
        cand_slot = ScheduleSlot(
            id=cand_id,
            day=day,
            start_time=minutes_to_time(start_min),
            end_time=minutes_to_time(end_min),
            room_id=room.id,
            room_name=f"{room.code} - {room.name}",
            lecturer_id=target_schedule.lecturer_id,
            lecturer_name=target_schedule.lecturer.name,
            class_id=target_schedule.class_id,
            class_name=target_schedule.course_class.code,
            course_name=target_schedule.course_class.course_name,
            enrolled_students=enrolled,
        )

        day_slots = [s for s in all_other_slots if s.day_key == day.lower()]
        day_slots.append(cand_slot)

        conflicts = detect_schedule_conflict(day_slots, method="sweep")
        cand_conflicts = [
            c
            for c in conflicts
            if str(c.schedule_1["id"]) == cand_id
            or str(c.schedule_2["id"]) == cand_id
        ]
        if cand_conflicts:
            reasons = "; ".join(f"{c.conflict_type}: {c.message}" for c in cand_conflicts)
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": f"Ditolak saring_saran (bentrok): {reasons}",
                }
            )
            continue

        key = (day, minutes_to_time(start_min), minutes_to_time(end_min), room.code)
        if key in accepted_keys:
            rejected.append(
                {
                    "candidate": cand,
                    "rejection_reason": "Kandidat duplikat dengan alternatif valid sebelumnya.",
                }
            )
            continue

        accepted_keys.add(key)
        disrupted_students = _count_student_disruptions(day, start_min, end_min, busy_map)
        validated.append(
            {
                "hari": day,
                "jam_mulai": minutes_to_time(start_min),
                "jam_selesai": minutes_to_time(end_min),
                "ruangan": room.code,
                "room_id": room.id,
                "room_name": room.name,
                "room_capacity": room.capacity,
                "student_disruption_count": disrupted_students,
                "reason": str(
                    cand.get(
                        "reason",
                        (
                            f"Ruangan {room.code} (kapasitas {room.capacity}) tersedia, "
                            f"bebas bentrok dosen & ruangan, gangguan mahasiswa: {disrupted_students}."
                        ),
                    )
                ),
                "validated": True,
                "validation_engine": "saring_saran -> detect_schedule_conflict (sweep_line)",
            }
        )
        if len(validated) >= max_results:
            break

    warning_msg: str | None = None
    if len(validated) < max_results:
        warning_msg = (
            f"Hanya ditemukan {len(validated)} alternatif valid dari target {max_results} "
            f"(tidak ada alternatif palsu yang dibuat; {len(rejected)} kandidat ditolak oleh saring_saran)."
        )

    return {
        "valid_alternatives": validated,
        "rejected_candidates": rejected,
        "valid_count": len(validated),
        "rejected_count": len(rejected),
        "warning": warning_msg,
    }


class AIReschedulingService:
    """Generates and strictly validates up to 3 conflict-free alternative schedules via `saring_saran`."""

    def __init__(self, scheduling_service: SchedulingService | None = None) -> None:
        self.scheduling_service = scheduling_service or SchedulingService()
        self.ai_log_file = settings.log_dir / "ai_rescheduling.jsonl"

    @staticmethod
    def _load_student_other_schedules(
        db: Session, class_id: int, exclude_schedule_id: int
    ) -> dict[str, list[tuple[int, int, set[int]]]]:
        """Map day -> list of (start_min, end_min, set_of_student_ids) for students in `class_id`."""
        enrolled_student_ids = set(
            db.scalars(
                select(KrsDetail.student_id).where(KrsDetail.kelas_id == class_id)
            ).all()
        )
        if not enrolled_student_ids:
            return {}

        other_krs = db.scalars(
            select(KrsDetail).where(
                KrsDetail.student_id.in_(enrolled_student_ids),
                KrsDetail.kelas_id != class_id,
            )
        ).all()

        class_to_students: dict[int, set[int]] = {}
        for k in other_krs:
            class_to_students.setdefault(k.kelas_id, set()).add(k.student_id)

        if not class_to_students:
            return {}

        other_schedules = db.scalars(
            select(Schedule).where(
                Schedule.class_id.in_(list(class_to_students.keys())),
                Schedule.id != exclude_schedule_id,
            )
        ).all()

        by_day: dict[str, list[tuple[int, int, set[int]]]] = {}
        for s in other_schedules:
            s_min = time_to_minutes(s.start_time)
            e_min = time_to_minutes(s.end_time)
            by_day.setdefault(normalize_day(s.day), []).append(
                (s_min, e_min, class_to_students.get(s.class_id, set()))
            )
        return by_day

    def _load_context(
        self, db: Session, schedule_id: int
    ) -> tuple[Schedule, list[ScheduleSlot], list[Room], dict[str, list[tuple[int, int, set[int]]]]]:
        stmt = (
            select(Schedule)
            .options(
                joinedload(Schedule.room),
                joinedload(Schedule.lecturer),
                joinedload(Schedule.course_class),
            )
            .where(Schedule.id == schedule_id)
        )
        target = db.scalars(stmt).first()
        if target is None:
            raise ResourceNotFoundError(f"Jadwal dengan ID {schedule_id} tidak ditemukan.")

        all_schedules = list(
            db.scalars(
                select(Schedule).options(
                    joinedload(Schedule.room),
                    joinedload(Schedule.lecturer),
                    joinedload(Schedule.course_class),
                )
            ).all()
        )
        all_other_slots = [
            normalize_schedule_slot(s) for s in all_schedules if s.id != schedule_id
        ]
        rooms = list(db.scalars(select(Room).order_by(Room.capacity, Room.code)).all())
        student_busy_map = self._load_student_other_schedules(
            db, target.class_id, exclude_schedule_id=schedule_id
        )
        return target, all_other_slots, rooms, student_busy_map

    def validate_recommendations(
        self,
        db: Session,
        schedule_id: int,
        candidates: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Validate arbitrary candidate recommendations via `saring_saran`."""
        target, all_other_slots, rooms, student_busy_map = self._load_context(
            db, schedule_id
        )
        result = saring_saran(
            candidates,
            target_schedule=target,
            all_other_slots=all_other_slots,
            rooms=rooms,
            student_busy_map=student_busy_map,
            max_results=max(3, len(candidates)),
        )
        return {
            "schedule_id": schedule_id,
            "current_schedule": SchedulingService.serialize_schedule_snapshot(target),
            **result,
        }

    def _generate_heuristic_candidates(
        self,
        *,
        target_schedule: Schedule,
        all_other_slots: list[ScheduleSlot],
        rooms: list[Room],
        student_busy_map: dict[str, list[tuple[int, int, set[int]]]],
        exclude_keys: set[tuple[str, str, str, str]],
        needed: int = 3,
    ) -> list[dict[str, Any]]:
        """CSP heuristic generator prioritizing zero student disruption, morning/afternoon slots, and tight room capacity fit."""
        duration = time_to_minutes(target_schedule.end_time) - time_to_minutes(
            target_schedule.start_time
        )
        if duration <= 0:
            duration = 120
        enrolled = target_schedule.course_class.enrolled_students

        eligible_rooms = sorted(
            [r for r in rooms if r.capacity >= enrolled],
            key=lambda r: (r.capacity - enrolled, r.code),
        )

        day_order = [normalize_day(target_schedule.day)] + [
            d for d in VALID_DAYS if d != normalize_day(target_schedule.day)
        ]

        scored_candidates: list[tuple[tuple[int, int, int, int, int], dict[str, Any]]] = []

        for day_rank, day in enumerate(day_order):
            day_slots = [s for s in all_other_slots if s.day_key == day.lower()]
            for start_min in PREFERRED_START_MINUTES:
                end_min = start_min + duration
                if end_min > 18 * 60:
                    continue

                lecturer_busy = any(
                    s.lecturer_id == target_schedule.lecturer_id
                    and s.start_min < end_min
                    and start_min < s.end_min
                    for s in day_slots
                )
                if lecturer_busy:
                    continue

                disruptions = _count_student_disruptions(
                    day, start_min, end_min, student_busy_map
                )
                time_tier = 0 if start_min <= 660 else (1 if start_min <= 840 else 2)
                is_saturday = 1 if day == "Sabtu" else 0

                for room in eligible_rooms:
                    key = (
                        day,
                        minutes_to_time(start_min),
                        minutes_to_time(end_min),
                        room.code,
                    )
                    if key in exclude_keys:
                        continue

                    room_busy = any(
                        s.room_id == room.id
                        and s.start_min < end_min
                        and start_min < s.end_min
                        for s in day_slots
                    )
                    if room_busy:
                        continue

                    waste = room.capacity - enrolled
                    period_label = (
                        "sesi pagi"
                        if time_tier == 0
                        else ("sesi siang" if time_tier == 1 else "sesi sore")
                    )
                    disruption_label = (
                        "tanpa bentrok jadwal mahasiswa"
                        if disruptions == 0
                        else f"gangguan minimal ({disruptions} mahasiswa)"
                    )
                    reason = (
                        f"Ruangan {room.code} tersedia (kapasitas {room.capacity} >= {enrolled} mhs), "
                        f"dosen {target_schedule.lecturer.name} tidak memiliki jadwal lain, "
                        f"prioritas {period_label}, dan {disruption_label}."
                    )
                    cand = {
                        "hari": day,
                        "jam_mulai": minutes_to_time(start_min),
                        "jam_selesai": minutes_to_time(end_min),
                        "ruangan": room.code,
                        "room_id": room.id,
                        "room_capacity": room.capacity,
                        "reason": reason,
                    }
                    score = (disruptions, is_saturday, time_tier, day_rank, waste)
                    scored_candidates.append((score, cand))
                    break

        scored_candidates.sort(key=lambda x: x[0])

        selected: list[dict[str, Any]] = []
        used_day_time: set[tuple[str, str]] = set()
        for _score, cand in scored_candidates:
            dt_key = (cand["hari"], cand["jam_mulai"])
            if dt_key in used_day_time:
                continue
            used_day_time.add(dt_key)
            selected.append(cand)
            if len(selected) >= needed:
                break

        return selected

    def _call_external_llm(
        self, prompt: str
    ) -> tuple[str | None, list[dict[str, Any]] | None]:
        """Optionally invoke Gemini or OpenAI REST API if configured via environment variables."""
        provider_pref = settings.ai_provider.lower()
        if provider_pref == "heuristic":
            return None, None

        if settings.gemini_api_key and provider_pref in ("auto", "gemini"):
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2},
            }
            try:
                with httpx.Client(timeout=settings.ai_timeout_seconds) as client:
                    resp = client.post(url, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    text_out = data["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = self._extract_json_array(text_out)
                    if parsed is not None:
                        return f"gemini:{settings.gemini_model}", parsed
            except Exception:
                pass

        if settings.openai_api_key and provider_pref in ("auto", "openai"):
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
            payload = {
                "model": settings.openai_model,
                "temperature": 0.2,
                "messages": [
                    {
                        "role": "system",
                        "content": "Anda adalah academic scheduling assistant. Jawab HANYA dengan JSON array berisi tepat 3 objek.",
                    },
                    {"role": "user", "content": prompt},
                ],
            }
            try:
                with httpx.Client(timeout=settings.ai_timeout_seconds) as client:
                    resp = client.post(url, headers=headers, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    text_out = data["choices"][0]["message"]["content"]
                    parsed = self._extract_json_array(text_out)
                    if parsed is not None:
                        return f"openai:{settings.openai_model}", parsed
            except Exception:
                pass

        return None, None

    @staticmethod
    def _extract_json_array(raw_text: str) -> list[dict[str, Any]] | None:
        cleaned = raw_text.strip()
        match = re.search(r"\[.*\]", cleaned, flags=re.DOTALL)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
        except json.JSONDecodeError:
            return None
        return None

    def _write_ai_log(
        self,
        db: Session,
        *,
        schedule_id: int,
        provider: str,
        prompt_summary: str,
        raw_candidates: list[dict[str, Any]],
        validated: list[dict[str, Any]],
        rejected: list[dict[str, Any]],
    ) -> AiLog:
        status = (
            "SUCCESS"
            if len(validated) == 3
            else ("PARTIAL" if validated else "NO_VALID_SLOTS")
        )
        log_row = AiLog(
            schedule_id=schedule_id,
            provider=provider,
            prompt_summary=prompt_summary,
            raw_candidates_json=json.dumps(raw_candidates, ensure_ascii=False),
            validated_alternatives_json=json.dumps(validated, ensure_ascii=False),
            rejected_candidates_json=json.dumps(rejected, ensure_ascii=False),
            status=status,
        )
        db.add(log_row)
        db.commit()
        db.refresh(log_row)

        entry = {
            "log_id": log_row.id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "schedule_id": schedule_id,
            "provider": provider,
            "status": status,
            "validated_count": len(validated),
            "rejected_count": len(rejected),
            "validated_alternatives": validated,
            "rejected_candidates": rejected,
        }
        with self.ai_log_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

        return log_row

    def suggest_alternatives(
        self,
        db: Session,
        schedule_id: int,
        *,
        custom_candidates: list[dict[str, Any]] | None = None,
        allow_fallback_fill: bool = True,
    ) -> dict[str, Any]:
        """Request 3 alternative schedules (Prompt Step 3) and filter EVERY candidate via `saring_saran`."""
        target, all_other_slots, rooms, student_busy_map = self._load_context(
            db, schedule_id
        )

        lecturer_slots = [
            s for s in all_other_slots if s.lecturer_id == target.lecturer_id
        ]
        available_preview = self._generate_heuristic_candidates(
            target_schedule=target,
            all_other_slots=all_other_slots,
            rooms=rooms,
            student_busy_map=student_busy_map,
            exclude_keys=set(),
            needed=10,
        )

        prompt = build_step3_prompt(
            target_schedule=target,
            available_slots=available_preview,
            rooms=rooms,
            lecturer_slots=lecturer_slots,
            enrolled_student_count=target.course_class.enrolled_students,
        )

        provider = "csp_heuristic_fallback"
        raw_candidates: list[dict[str, Any]] = []

        if custom_candidates is not None:
            provider = "custom_ai_input"
            raw_candidates = list(custom_candidates)
        else:
            llm_provider, llm_candidates = self._call_external_llm(prompt)
            if llm_provider and llm_candidates:
                provider = llm_provider
                raw_candidates = llm_candidates
            else:
                raw_candidates = available_preview[:3]

        # Mandatory validation gate via `saring_saran`
        first_pass = saring_saran(
            raw_candidates,
            target_schedule=target,
            all_other_slots=all_other_slots,
            rooms=rooms,
            student_busy_map=student_busy_map,
            max_results=3,
        )
        validated = list(first_pass["valid_alternatives"])
        rejected = list(first_pass["rejected_candidates"])
        accepted_keys = {
            (v["hari"], v["jam_mulai"], v["jam_selesai"], v["ruangan"])
            for v in validated
        }

        if allow_fallback_fill and len(validated) < 3:
            fallback_cands = self._generate_heuristic_candidates(
                target_schedule=target,
                all_other_slots=all_other_slots,
                rooms=rooms,
                student_busy_map=student_busy_map,
                exclude_keys=accepted_keys,
                needed=3 - len(validated),
            )
            if fallback_cands:
                if provider != "csp_heuristic_fallback":
                    provider = f"{provider}+csp_fallback"
                second_pass = saring_saran(
                    fallback_cands,
                    target_schedule=target,
                    all_other_slots=all_other_slots,
                    rooms=rooms,
                    student_busy_map=student_busy_map,
                    max_results=3 - len(validated),
                )
                validated.extend(second_pass["valid_alternatives"])
                rejected.extend(second_pass["rejected_candidates"])

        log_row = self._write_ai_log(
            db,
            schedule_id=schedule_id,
            provider=provider,
            prompt_summary=prompt,
            raw_candidates=raw_candidates,
            validated=validated,
            rejected=rejected,
        )

        warning_msg: str | None = None
        if len(validated) < 3:
            warning_msg = (
                f"Hanya tersedia {len(validated)} alternatif valid yang memenuhi seluruh syarat "
                f"(kapasitas ruangan, bebas bentrok dosen & ruangan). Sistem tidak membuat alternatif palsu."
            )

        alternatives_json = [
            {
                "hari": v["hari"],
                "jam_mulai": v["jam_mulai"],
                "jam_selesai": v["jam_selesai"],
                "ruangan": v["ruangan"],
                "room_id": v["room_id"],
                "room_name": v["room_name"],
                "room_capacity": v["room_capacity"],
                "student_disruption_count": v["student_disruption_count"],
                "reason": v["reason"],
                "validated": v["validated"],
            }
            for v in validated
        ]

        return {
            "log_id": log_row.id,
            "schedule_id": schedule_id,
            "current_schedule": SchedulingService.serialize_schedule_snapshot(target),
            "provider": provider,
            "prompt_step3": prompt,
            "validated_count": len(alternatives_json),
            "rejected_count": len(rejected),
            "warning": warning_msg,
            "alternatives": alternatives_json,
            "rejected_candidates": rejected,
        }

    def apply_alternative(
        self,
        db: Session,
        schedule_id: int,
        *,
        hari: str,
        jam_mulai: str,
        jam_selesai: str,
        ruangan: str | None = None,
        room_id: int | None = None,
        reason: str = "Penerapan rekomendasi AI Rescheduling",
    ) -> tuple[Schedule, list[dict[str, Any]], int]:
        """Re-validate and apply an AI-recommended slot through SchedulingService (Outbox + Observer + KRSInvalidator)."""
        resolved_room_id = room_id
        if resolved_room_id is None and ruangan:
            room = db.scalars(
                select(Room).where(Room.code == ruangan.strip().upper())
            ).first()
            if room is None:
                room = db.scalars(
                    select(Room).where(Room.code == ruangan.strip())
                ).first()
            if room is not None:
                resolved_room_id = room.id

        return self.scheduling_service.update_schedule(
            db,
            schedule_id,
            day=hari,
            start_time=jam_mulai,
            end_time=jam_selesai,
            room_id=resolved_room_id,
            reason=reason,
        )
