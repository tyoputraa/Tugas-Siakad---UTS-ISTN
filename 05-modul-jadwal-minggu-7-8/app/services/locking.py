"""Concurrency control: application mutex + database transaction / row-level locking."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from collections.abc import Iterator
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.entities import Lecturer, Room


class ScheduleLockManager:
    """Prevents race conditions when concurrent requests create/update overlapping schedules.

    - In-process: acquires a reentrant lock (RLock) to serialize critical scheduling sections.
    - Database level:
      * SQLite: promotes transaction to BEGIN IMMEDIATE when starting fresh so writers serialize.
      * PostgreSQL/MySQL: locks target Room and Lecturer rows using SELECT ... FOR UPDATE.
    """

    def __init__(self) -> None:
        self._mutex = threading.RLock()

    @contextmanager
    def acquire(
        self,
        db: Session,
        room_id: int | None = None,
        lecturer_id: int | None = None,
    ) -> Iterator[None]:
        with self._mutex:
            dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
            if dialect == "sqlite":
                if not db.in_transaction():
                    db.execute(text("BEGIN IMMEDIATE"))
            else:
                if room_id is not None:
                    db.execute(
                        select(Room).where(Room.id == room_id).with_for_update()
                    )
                if lecturer_id is not None:
                    db.execute(
                        select(Lecturer)
                        .where(Lecturer.id == lecturer_id)
                        .with_for_update()
                    )
            yield


schedule_lock_manager = ScheduleLockManager()
