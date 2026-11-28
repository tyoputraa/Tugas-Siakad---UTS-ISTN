"""Transactional Outbox Pattern & OutboxDispatcher with Idempotency Key and Retry Support."""

from __future__ import annotations

import json
import uuid
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Notification, OutboxEvent, utcnow
from app.observers.base import ScheduleEvent, ScheduleSubject
from app.observers.concrete import build_default_notification_manager


class OutboxDispatcher:
    """Processes committed `outbox_events` reliably through ScheduleSubject & NotificationManager.

    Guarantees:
    1. Outbox rows are written in the SAME DB transaction as schedule changes (`enqueue_event`).
    2. Notifications are dispatched ONLY AFTER the schedule transaction commits.
    3. Idempotency key prevents duplicate enqueue and duplicate delivery.
    4. Failed deliveries are marked `FAILED` and can be safely retried until `PROCESSED`.
    5. Already `PROCESSED` events are never dispatched a second time.
    """

    def __init__(
        self,
        subject: ScheduleSubject | None = None,
        max_attempts: int = 5,
    ) -> None:
        self.subject: ScheduleSubject = subject or build_default_notification_manager()
        self.max_attempts = max_attempts

    @staticmethod
    def generate_idempotency_key(
        event_type: str, schedule_id: int | None, unique_suffix: str | None = None
    ) -> str:
        suffix = unique_suffix or uuid.uuid4().hex
        return f"{event_type}:{schedule_id or 'none'}:{suffix}"

    @staticmethod
    def enqueue_event(
        db: Session,
        *,
        event_type: str,
        event: ScheduleEvent | dict[str, Any],
        idempotency_key: str | None = None,
    ) -> OutboxEvent:
        """Persist an OutboxEvent inside the caller's active DB transaction (no commit here)."""
        payload_dict = event.to_dict() if isinstance(event, ScheduleEvent) else dict(event)
        payload_dict["event_type"] = event_type
        key = idempotency_key or payload_dict.get("idempotency_key") or OutboxDispatcher.generate_idempotency_key(
            event_type, payload_dict.get("schedule_id")
        )
        payload_dict["idempotency_key"] = key

        # Idempotent enqueue: if the same idempotency_key already exists, return it without duplicating
        existing = db.scalars(
            select(OutboxEvent).where(OutboxEvent.idempotency_key == key)
        ).first()
        if existing is not None:
            return existing

        outbox_row = OutboxEvent(
            event_type=event_type,
            payload=json.dumps(payload_dict, ensure_ascii=False),
            status="PENDING",
            idempotency_key=key,
            attempts=0,
            last_error=None,
            created_at=utcnow(),
            processed_at=None,
        )
        db.add(outbox_row)
        db.flush()
        return outbox_row

    def dispatch_event(
        self,
        db: Session,
        event_id: int,
        *,
        require_all_observers: bool = True,
    ) -> dict[str, Any]:
        """Dispatch a single committed OutboxEvent by ID with idempotency & retry handling."""
        outbox = db.get(OutboxEvent, event_id)
        if outbox is None:
            return {
                "event_id": event_id,
                "status": "NOT_FOUND",
                "notifications": [],
            }

        # Idempotency guard 1: already processed
        if outbox.status == "PROCESSED":
            return {
                "event_id": outbox.id,
                "idempotency_key": outbox.idempotency_key,
                "status": "SKIPPED_ALREADY_PROCESSED",
                "notifications": [],
            }

        # Idempotency guard 2: notifications already recorded for this outbox event
        existing_notifs = db.scalars(
            select(Notification).where(Notification.outbox_event_id == outbox.id)
        ).all()
        if existing_notifs:
            outbox.status = "PROCESSED"
            outbox.processed_at = outbox.processed_at or utcnow()
            db.commit()
            return {
                "event_id": outbox.id,
                "idempotency_key": outbox.idempotency_key,
                "status": "SKIPPED_ALREADY_PROCESSED",
                "notifications": [],
            }

        outbox.status = "PROCESSING"
        outbox.attempts += 1
        db.flush()

        payload_dict = json.loads(outbox.payload)
        payload_dict["outbox_event_id"] = outbox.id
        payload_dict["idempotency_key"] = outbox.idempotency_key
        schedule_event = ScheduleEvent.from_dict(payload_dict)

        try:
            # Savepoint so if delivery fails, partial notifications roll back cleanly for retry
            with db.begin_nested():
                dispatched = self.subject.notify(
                    outbox.event_type,
                    schedule_event,
                    db=db,
                    raise_on_error=False,
                )
                if require_all_observers and self.subject.last_errors:
                    err_summary = "; ".join(
                        f"{e['observer']}: {e['error']}"
                        for e in self.subject.last_errors
                    )
                    raise RuntimeError(err_summary)

            outbox.status = "PROCESSED"
            outbox.last_error = None
            outbox.processed_at = utcnow()
            db.commit()
            return {
                "event_id": outbox.id,
                "idempotency_key": outbox.idempotency_key,
                "status": "PROCESSED",
                "attempts": outbox.attempts,
                "notifications": dispatched,
            }
        except Exception as exc:
            outbox.status = "FAILED"
            outbox.last_error = str(exc)
            db.commit()
            return {
                "event_id": outbox.id,
                "idempotency_key": outbox.idempotency_key,
                "status": "FAILED",
                "attempts": outbox.attempts,
                "error": str(exc),
                "notifications": [],
            }

    def dispatch_pending(self, db: Session, limit: int = 50) -> list[dict[str, Any]]:
        """Process all PENDING and retryable FAILED outbox events."""
        stmt = (
            select(OutboxEvent)
            .where(
                OutboxEvent.status.in_(["PENDING", "FAILED"]),
                OutboxEvent.attempts < self.max_attempts,
            )
            .order_by(OutboxEvent.created_at.asc(), OutboxEvent.id.asc())
            .limit(limit)
        )
        events = list(db.scalars(stmt).all())
        results: list[dict[str, Any]] = []
        for ev in events:
            results.append(self.dispatch_event(db, ev.id))
        return results
