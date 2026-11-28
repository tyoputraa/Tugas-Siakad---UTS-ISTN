"""Conflict Detection Algorithms: Naive O(n^2), Sweep Line O(n log n + k), and Interval Tree.

Half-open interval convention: [start_time, end_time).
Two intervals [s1, e1) and [s2, e2) overlap iff s1 < e2 and s2 < e1.
Adjacent intervals such as [08:00, 10:00) and [10:00, 12:00) do NOT overlap.
"""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any, Iterable, Literal

VALID_DAYS = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu")
DAY_NORMALIZE_MAP = {d.lower(): d for d in VALID_DAYS}


def time_to_minutes(time_str: str) -> int:
    """Convert 'HH:MM' string into total minutes from 00:00."""
    if not isinstance(time_str, str) or ":" not in time_str:
        raise ValueError(f"Format waktu tidak valid (harus HH:MM): {time_str!r}")
    parts = time_str.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Format waktu tidak valid (harus HH:MM): {time_str!r}")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Jam/menit di luar rentang valid (00:00-23:59): {time_str!r}")
    return hour * 60 + minute


def minutes_to_time(minutes: int) -> str:
    """Convert total minutes from midnight back into 'HH:MM'."""
    h, m = divmod(minutes, 60)
    return f"{h:02d}:{m:02d}"


def normalize_day(day: str) -> str:
    """Normalize Indonesian day name capitalization."""
    cleaned = str(day).strip()
    key = cleaned.lower()
    return DAY_NORMALIZE_MAP.get(key, cleaned)


@dataclass(frozen=True)
class ScheduleSlot:
    """Canonical representation of a schedule entry for conflict algorithms."""

    id: int | str
    day: str
    start_time: str
    end_time: str
    room_id: int | str
    lecturer_id: int | str
    class_id: int | str | None = None
    room_name: str = ""
    lecturer_name: str = ""
    class_name: str = ""
    course_name: str = ""
    enrolled_students: int = 0

    @property
    def start_min(self) -> int:
        return time_to_minutes(self.start_time)

    @property
    def end_min(self) -> int:
        return time_to_minutes(self.end_time)

    @property
    def day_key(self) -> str:
        return normalize_day(self.day).lower()

    @property
    def room_key(self) -> str:
        return str(self.room_id)

    @property
    def lecturer_key(self) -> str:
        return str(self.lecturer_id)

    @property
    def class_key(self) -> str | None:
        return str(self.class_id) if self.class_id is not None else None

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "day": normalize_day(self.day),
            "start_time": self.start_time,
            "end_time": self.end_time,
            "room_id": self.room_id,
            "room_name": self.room_name or str(self.room_id),
            "lecturer_id": self.lecturer_id,
            "lecturer_name": self.lecturer_name or str(self.lecturer_id),
            "class_id": self.class_id,
            "class_name": self.class_name or (str(self.class_id) if self.class_id is not None else ""),
            "course_name": self.course_name,
            "enrolled_students": self.enrolled_students,
        }


@dataclass(frozen=True)
class ConflictDetail:
    """Detailed conflict report between two schedules."""

    conflict_type: Literal["room_conflict", "lecturer_conflict", "time_overlap"]
    schedule_1: dict[str, Any]
    schedule_2: dict[str, Any]
    affected_schedules: list[dict[str, Any]]
    resource_type: str
    resource_id: int | str
    resource_name: str
    day: str
    overlap_start: str
    overlap_end: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def canonical_key(self) -> tuple[str, str, str, str]:
        """Deterministic tuple key for set equality across algorithms."""
        id1 = str(self.schedule_1["id"])
        id2 = str(self.schedule_2["id"])
        lo, hi = (id1, id2) if id1 <= id2 else (id2, id1)
        return (self.conflict_type, lo, hi, str(self.resource_id))


def normalize_schedule_slot(item: Any, fallback_index: int = 0) -> ScheduleSlot:
    """Accept ScheduleSlot, ORM Schedule model, or dict (Indonesian/English keys)."""
    if isinstance(item, ScheduleSlot):
        return item

    if isinstance(item, dict):
        sched_id = item.get("id", f"tmp-{fallback_index}")
        day = normalize_day(item.get("day", item.get("hari", "")))
        start_time = str(item.get("start_time", item.get("jam_mulai", ""))).strip()
        end_time = str(item.get("end_time", item.get("jam_selesai", ""))).strip()
        room_id = item.get("room_id", item.get("ruangan", item.get("room", "")))
        room_name = str(item.get("room_name", item.get("ruangan", room_id)))
        lecturer_id = item.get("lecturer_id", item.get("dosen", item.get("lecturer", "")))
        lecturer_name = str(item.get("lecturer_name", item.get("dosen", lecturer_id)))
        class_id = item.get("class_id", item.get("kelas_id", item.get("kelas")))
        class_name = str(item.get("class_name", item.get("kelas", class_id or "")))
        course_name = str(item.get("course_name", item.get("mata_kuliah", "")))
        enrolled = int(item.get("enrolled_students", item.get("jumlah_mahasiswa", 0)) or 0)
        return ScheduleSlot(
            id=sched_id,
            day=day,
            start_time=start_time,
            end_time=end_time,
            room_id=room_id,
            lecturer_id=lecturer_id,
            class_id=class_id,
            room_name=room_name,
            lecturer_name=lecturer_name,
            class_name=class_name,
            course_name=course_name,
            enrolled_students=enrolled,
        )

    # SQLAlchemy ORM Schedule entity
    room_obj = getattr(item, "room", None)
    lecturer_obj = getattr(item, "lecturer", None)
    class_obj = getattr(item, "course_class", None)

    return ScheduleSlot(
        id=getattr(item, "id", f"tmp-{fallback_index}"),
        day=normalize_day(getattr(item, "day")),
        start_time=getattr(item, "start_time"),
        end_time=getattr(item, "end_time"),
        room_id=getattr(item, "room_id"),
        lecturer_id=getattr(item, "lecturer_id"),
        class_id=getattr(item, "class_id", None),
        room_name=f"{room_obj.code} - {room_obj.name}" if room_obj else str(getattr(item, "room_id")),
        lecturer_name=lecturer_obj.name if lecturer_obj else str(getattr(item, "lecturer_id")),
        class_name=f"{class_obj.code} ({class_obj.course_name})" if class_obj else str(getattr(item, "class_id", "")),
        course_name=class_obj.course_name if class_obj else "",
        enrolled_students=class_obj.enrolled_students if class_obj else 0,
    )


def _canonical_pair(a: ScheduleSlot, b: ScheduleSlot) -> tuple[ScheduleSlot, ScheduleSlot]:
    key_a = (str(a.id), a.start_min, a.end_min, a.room_key, a.lecturer_key)
    key_b = (str(b.id), b.start_min, b.end_min, b.room_key, b.lecturer_key)
    return (a, b) if key_a <= key_b else (b, a)


def _build_conflict_details(a: ScheduleSlot, b: ScheduleSlot) -> list[ConflictDetail]:
    """Evaluate all conflict dimensions between two overlapping schedules on the same day."""
    first, second = _canonical_pair(a, b)
    ov_start = max(first.start_min, second.start_min)
    ov_end = min(first.end_min, second.end_min)
    if ov_start >= ov_end:
        return []

    s1_dict = first.to_summary_dict()
    s2_dict = second.to_summary_dict()
    ov_start_str = minutes_to_time(ov_start)
    ov_end_str = minutes_to_time(ov_end)
    day_label = normalize_day(first.day)

    conflicts: list[ConflictDetail] = []

    if first.room_key == second.room_key:
        r_name = first.room_name or str(first.room_id)
        conflicts.append(
            ConflictDetail(
                conflict_type="room_conflict",
                schedule_1=s1_dict,
                schedule_2=s2_dict,
                affected_schedules=[s1_dict, s2_dict],
                resource_type="room",
                resource_id=first.room_id,
                resource_name=r_name,
                day=day_label,
                overlap_start=ov_start_str,
                overlap_end=ov_end_str,
                message=(
                    f"Bentrok ruangan {r_name} pada hari {day_label} "
                    f"pukul {ov_start_str}-{ov_end_str} antara jadwal #{first.id} dan #{second.id}."
                ),
            )
        )

    if first.lecturer_key == second.lecturer_key:
        l_name = first.lecturer_name or str(first.lecturer_id)
        conflicts.append(
            ConflictDetail(
                conflict_type="lecturer_conflict",
                schedule_1=s1_dict,
                schedule_2=s2_dict,
                affected_schedules=[s1_dict, s2_dict],
                resource_type="lecturer",
                resource_id=first.lecturer_id,
                resource_name=l_name,
                day=day_label,
                overlap_start=ov_start_str,
                overlap_end=ov_end_str,
                message=(
                    f"Bentrok dosen {l_name} pada hari {day_label} "
                    f"pukul {ov_start_str}-{ov_end_str} antara jadwal #{first.id} dan #{second.id}."
                ),
            )
        )

    if first.class_key is not None and first.class_key == second.class_key:
        c_name = first.class_name or str(first.class_id)
        conflicts.append(
            ConflictDetail(
                conflict_type="time_overlap",
                schedule_1=s1_dict,
                schedule_2=s2_dict,
                affected_schedules=[s1_dict, s2_dict],
                resource_type="class",
                resource_id=first.class_id,  # type: ignore[arg-type]
                resource_name=c_name,
                day=day_label,
                overlap_start=ov_start_str,
                overlap_end=ov_end_str,
                message=(
                    f"Bentrok waktu (time overlap) kelas {c_name} pada hari {day_label} "
                    f"pukul {ov_start_str}-{ov_end_str} antara jadwal #{first.id} dan #{second.id}."
                ),
            )
        )

    return conflicts


def _sort_conflicts(conflicts: list[ConflictDetail]) -> list[ConflictDetail]:
    """Deterministic ordering of conflicts."""
    return sorted(
        conflicts,
        key=lambda c: (
            c.day,
            c.overlap_start,
            c.overlap_end,
            c.conflict_type,
            str(c.schedule_1["id"]),
            str(c.schedule_2["id"]),
        ),
    )


def detect_naive(schedules: Iterable[Any]) -> list[ConflictDetail]:
    """Baseline O(n^2) pairwise conflict detector.

    Compares every unique pair (i, j) for same day, overlapping half-open time [start, end),
    and shared room, lecturer, or class.
    """
    slots = [normalize_schedule_slot(s, idx) for idx, s in enumerate(schedules)]
    conflicts: list[ConflictDetail] = []
    n = len(slots)

    for i in range(n):
        a = slots[i]
        a_start, a_end = a.start_min, a.end_min
        if a_start >= a_end:
            continue
        for j in range(i + 1, n):
            b = slots[j]
            if a.day_key != b.day_key:
                continue
            b_start, b_end = b.start_min, b.end_min
            if b_start >= b_end:
                continue
            if a_start < b_end and b_start < a_end:
                conflicts.extend(_build_conflict_details(a, b))

    return _sort_conflicts(conflicts)


def _detect_sweep_line(slots: list[ScheduleSlot]) -> list[ConflictDetail]:
    """Optimized O(n log n + k) Sweep Line conflict detector using resource-indexed active sets.

    Events per day:
    - (end_min, 0, idx): END event processed BEFORE START at equal timestamps (half-open [start, end))
    - (start_min, 1, idx): START event checks active sets for matching room, lecturer, and class in O(1) per conflict.
    """
    by_day: dict[str, list[ScheduleSlot]] = defaultdict(list)
    for slot in slots:
        if slot.start_min < slot.end_min:
            by_day[slot.day_key].append(slot)

    conflicts: list[ConflictDetail] = []

    for day_slots in by_day.values():
        events: list[tuple[int, int, int]] = []
        for idx, slot in enumerate(day_slots):
            events.append((slot.end_min, 0, idx))
            events.append((slot.start_min, 1, idx))

        # Sort by time ascending, then END (0) before START (1)
        events.sort(key=lambda e: (e[0], e[1], e[2]))

        active_by_room: dict[str, set[int]] = defaultdict(set)
        active_by_lecturer: dict[str, set[int]] = defaultdict(set)
        active_by_class: dict[str, set[int]] = defaultdict(set)

        for _time_min, ev_type, idx in events:
            slot = day_slots[idx]
            if ev_type == 0:
                active_by_room[slot.room_key].discard(idx)
                active_by_lecturer[slot.lecturer_key].discard(idx)
                if slot.class_key is not None:
                    active_by_class[slot.class_key].discard(idx)
            else:
                # Candidate active schedules that share at least one constrained resource
                candidate_indices: set[int] = set()
                candidate_indices.update(active_by_room[slot.room_key])
                candidate_indices.update(active_by_lecturer[slot.lecturer_key])
                if slot.class_key is not None:
                    candidate_indices.update(active_by_class[slot.class_key])

                for other_idx in candidate_indices:
                    conflicts.extend(_build_conflict_details(day_slots[other_idx], slot))

                active_by_room[slot.room_key].add(idx)
                active_by_lecturer[slot.lecturer_key].add(idx)
                if slot.class_key is not None:
                    active_by_class[slot.class_key].add(idx)

    return _sort_conflicts(conflicts)


class _IntervalNode:
    """Node in an augmented binary search Interval Tree keyed by start_min."""

    __slots__ = ("start", "end", "slot", "max_end", "left", "right", "height")

    def __init__(self, slot: ScheduleSlot) -> None:
        self.start: int = slot.start_min
        self.end: int = slot.end_min
        self.slot: ScheduleSlot = slot
        self.max_end: int = slot.end_min
        self.left: _IntervalNode | None = None
        self.right: _IntervalNode | None = None
        self.height: int = 1


class IntervalTree:
    """Self-balancing AVL Interval Tree for O(log n + m) overlap queries on half-open [start, end)."""

    def __init__(self) -> None:
        self.root: _IntervalNode | None = None

    @staticmethod
    def _height(node: _IntervalNode | None) -> int:
        return node.height if node else 0

    @staticmethod
    def _max_end(node: _IntervalNode | None) -> int:
        return node.max_end if node else -1

    def _update(self, node: _IntervalNode) -> None:
        node.height = 1 + max(self._height(node.left), self._height(node.right))
        node.max_end = max(node.end, self._max_end(node.left), self._max_end(node.right))

    def _rotate_right(self, y: _IntervalNode) -> _IntervalNode:
        x = y.left
        assert x is not None
        t2 = x.right
        x.right = y
        y.left = t2
        self._update(y)
        self._update(x)
        return x

    def _rotate_left(self, x: _IntervalNode) -> _IntervalNode:
        y = x.right
        assert y is not None
        t2 = y.left
        y.left = x
        x.right = t2
        self._update(x)
        self._update(y)
        return y

    def _balance(self, node: _IntervalNode) -> _IntervalNode:
        self._update(node)
        bf = self._height(node.left) - self._height(node.right)
        if bf > 1:
            assert node.left is not None
            if self._height(node.left.right) > self._height(node.left.left):
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)
        if bf < -1:
            assert node.right is not None
            if self._height(node.right.left) > self._height(node.right.right):
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)
        return node

    def _insert(self, node: _IntervalNode | None, slot: ScheduleSlot) -> _IntervalNode:
        if node is None:
            return _IntervalNode(slot)
        if (slot.start_min, slot.end_min, str(slot.id)) < (
            node.start,
            node.end,
            str(node.slot.id),
        ):
            node.left = self._insert(node.left, slot)
        else:
            node.right = self._insert(node.right, slot)
        return self._balance(node)

    def insert(self, slot: ScheduleSlot) -> None:
        self.root = self._insert(self.root, slot)

    def query_overlaps(self, start: int, end: int) -> list[ScheduleSlot]:
        """Return all stored ScheduleSlots overlapping half-open [start, end)."""
        results: list[ScheduleSlot] = []
        stack: list[_IntervalNode | None] = [self.root]
        while stack:
            node = stack.pop()
            if node is None:
                continue
            # Prune entire subtree if max_end <= start (no interval in subtree can reach > start)
            if node.max_end <= start:
                continue
            if node.start < end and start < node.end:
                results.append(node.slot)
            # Only traverse right subtree if node.start < end (all right nodes have start >= node.start)
            if node.right is not None and node.start < end:
                stack.append(node.right)
            if node.left is not None and node.left.max_end > start:
                stack.append(node.left)
        return results


def detect_interval_tree(schedules: Iterable[Any]) -> list[ConflictDetail]:
    """Interval Tree conflict detector using resource-partitioned AVL Interval Trees.

    Partitioning trees by (day, room), (day, lecturer), and (day, class) ensures each
    insertion/query runs in O(log n + k_i) with zero false-positive overlap scans.
    """
    slots = [normalize_schedule_slot(s, idx) for idx, s in enumerate(schedules)]
    room_trees: dict[tuple[str, str], IntervalTree] = defaultdict(IntervalTree)
    lecturer_trees: dict[tuple[str, str], IntervalTree] = defaultdict(IntervalTree)
    class_trees: dict[tuple[str, str], IntervalTree] = defaultdict(IntervalTree)

    conflicts: list[ConflictDetail] = []
    seen_pairs: set[tuple[str, str, str, str]] = set()

    for slot in slots:
        if slot.start_min >= slot.end_min:
            continue

        day_k = slot.day_key
        candidates: list[ScheduleSlot] = []
        candidates.extend(room_trees[(day_k, slot.room_key)].query_overlaps(slot.start_min, slot.end_min))
        candidates.extend(
            lecturer_trees[(day_k, slot.lecturer_key)].query_overlaps(slot.start_min, slot.end_min)
        )
        if slot.class_key is not None:
            candidates.extend(
                class_trees[(day_k, slot.class_key)].query_overlaps(slot.start_min, slot.end_min)
            )

        for other in candidates:
            for c in _build_conflict_details(other, slot):
                ckey = c.canonical_key()
                if ckey not in seen_pairs:
                    seen_pairs.add(ckey)
                    conflicts.append(c)

        room_trees[(day_k, slot.room_key)].insert(slot)
        lecturer_trees[(day_k, slot.lecturer_key)].insert(slot)
        if slot.class_key is not None:
            class_trees[(day_k, slot.class_key)].insert(slot)

    return _sort_conflicts(conflicts)


def detect_schedule_conflict(
    schedules: Iterable[Any],
    method: Literal["sweep", "interval_tree"] = "sweep",
) -> list[ConflictDetail]:
    """Primary optimized conflict detection entry point.

    Defaults to Sweep Line O(n log n + k) and also supports AVL Interval Tree ('interval_tree').
    Returns ALL conflicting pairs (room_conflict, lecturer_conflict, time_overlap).
    """
    slots = [normalize_schedule_slot(s, idx) for idx, s in enumerate(schedules)]
    if method == "interval_tree":
        return detect_interval_tree(slots)
    return _detect_sweep_line(slots)


def benchmark_conflict_detectors(schedules: Iterable[Any]) -> dict[str, Any]:
    """Compare execution time and result equivalence across Naive, Sweep Line, and Interval Tree."""
    slots = [normalize_schedule_slot(s, idx) for idx, s in enumerate(schedules)]

    t0 = time.perf_counter()
    naive_res = detect_naive(slots)
    t_naive_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    sweep_res = detect_schedule_conflict(slots, method="sweep")
    t_sweep_ms = (time.perf_counter() - t1) * 1000.0

    t2 = time.perf_counter()
    tree_res = detect_schedule_conflict(slots, method="interval_tree")
    t_tree_ms = (time.perf_counter() - t2) * 1000.0

    naive_keys = {c.canonical_key() for c in naive_res}
    sweep_keys = {c.canonical_key() for c in sweep_res}
    tree_keys = {c.canonical_key() for c in tree_res}

    return {
        "schedule_count": len(slots),
        "conflict_count": len(sweep_res),
        "algorithms": {
            "naive_o_n2": {
                "duration_ms": round(t_naive_ms, 4),
                "conflicts_found": len(naive_res),
            },
            "sweep_line_o_nlogn": {
                "duration_ms": round(t_sweep_ms, 4),
                "conflicts_found": len(sweep_res),
            },
            "interval_tree_o_nlogn": {
                "duration_ms": round(t_tree_ms, 4),
                "conflicts_found": len(tree_res),
            },
        },
        "results_identical": (naive_keys == sweep_keys == tree_keys),
    }
