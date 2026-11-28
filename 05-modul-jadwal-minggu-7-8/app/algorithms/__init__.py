"""Conflict detection algorithms package."""

from app.algorithms.conflict_detector import (
    ConflictDetail,
    IntervalTree,
    ScheduleSlot,
    benchmark_conflict_detectors,
    detect_interval_tree,
    detect_naive,
    detect_schedule_conflict,
    minutes_to_time,
    normalize_schedule_slot,
    time_to_minutes,
)

__all__ = [
    "ScheduleSlot",
    "ConflictDetail",
    "IntervalTree",
    "time_to_minutes",
    "minutes_to_time",
    "normalize_schedule_slot",
    "detect_naive",
    "detect_schedule_conflict",
    "detect_interval_tree",
    "benchmark_conflict_detectors",
]
