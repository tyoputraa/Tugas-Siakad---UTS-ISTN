from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import get_settings
from app.database import SessionLocal
from app.services.billing_service import BillingService
from app.services.reminder_service import ReminderService

logger = logging.getLogger("spp.scheduler")


class SchedulerService:
    """Mengelola seluruh background cron job APScheduler (generate billing semester, denda, reminder)."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.scheduler = BackgroundScheduler(timezone="Asia/Jakarta")
        self._started = False
        self.last_runs: dict[str, dict[str, Any]] = {}

    def _run_semester_billing_job(self) -> dict[str, Any]:
        db = SessionLocal()
        try:
            service = BillingService(db)
            sem_code = service.get_current_semester_code()
            result = service.generate_billing(sem_code)
            self.last_runs["semester_billing_job"] = {
                "ran_at": datetime.now().isoformat(),
                "status": "success",
                "summary": (
                    f"Semester {result['semester']}: {result['created_count']} tagihan dibuat, "
                    f"{result['skipped_count']} dilewati (sudah ada)."
                ),
            }
            logger.info("Scheduled semester_billing_job selesai: %s", self.last_runs["semester_billing_job"])
            return result
        except Exception as exc:
            self.last_runs["semester_billing_job"] = {
                "ran_at": datetime.now().isoformat(),
                "status": "error",
                "summary": str(exc),
            }
            logger.exception("Error pada semester_billing_job")
            raise
        finally:
            db.close()

    def _run_daily_penalty_job(self) -> dict[str, Any]:
        db = SessionLocal()
        try:
            result = BillingService(db).apply_late_penalties(as_of=date.today())
            self.last_runs["daily_penalty_job"] = {
                "ran_at": datetime.now().isoformat(),
                "status": "success",
                "summary": (
                    f"Diperiksa {result['checked_count']} tagihan; "
                    f"{result['updated_count']} diperbarui ({result['marked_overdue_count']} baru overdue)."
                ),
            }
            logger.info("Scheduled daily_penalty_job selesai: %s", self.last_runs["daily_penalty_job"])
            return result
        except Exception as exc:
            self.last_runs["daily_penalty_job"] = {
                "ran_at": datetime.now().isoformat(),
                "status": "error",
                "summary": str(exc),
            }
            logger.exception("Error pada daily_penalty_job")
            raise
        finally:
            db.close()

    def _run_daily_reminder_job(self) -> dict[str, Any]:
        db = SessionLocal()
        try:
            result = ReminderService(db).run_scheduled_reminders(as_of=date.today())
            self.last_runs["daily_reminder_job"] = {
                "ran_at": datetime.now().isoformat(),
                "status": "success",
                "summary": (
                    f"Terkirim {result['sent_count']} reminder baru; "
                    f"{result['skipped_duplicate_count']} duplikat dilewati."
                ),
            }
            logger.info("Scheduled daily_reminder_job selesai: %s", self.last_runs["daily_reminder_job"])
            return result
        except Exception as exc:
            self.last_runs["daily_reminder_job"] = {
                "ran_at": datetime.now().isoformat(),
                "status": "error",
                "summary": str(exc),
            }
            logger.exception("Error pada daily_reminder_job")
            raise
        finally:
            db.close()

    def start(self) -> None:
        if self._started or not self.settings.scheduler_enabled:
            return

        if getattr(self.scheduler, "state", 0) != 0:
            self.scheduler = BackgroundScheduler(timezone="Asia/Jakarta")
        elif self.scheduler is None:
            self.scheduler = BackgroundScheduler(timezone="Asia/Jakarta")

        # 1. Generate billing otomatis setiap awal semester (1 Februari & 1 September pukul 00:05)
        self.scheduler.add_job(
            self._run_semester_billing_job,
            trigger=CronTrigger(month="2,9", day="1", hour=0, minute=5),
            id="semester_billing_job",
            name="Generate Billing SPP Otomatis Awal Semester",
            replace_existing=True,
        )

        # 2. Perhitungan status overdue & denda keterlambatan harian (pukul 00:30)
        self.scheduler.add_job(
            self._run_daily_penalty_job,
            trigger=CronTrigger(hour=0, minute=30),
            id="daily_penalty_job",
            name="Evaluasi Overdue & Denda Keterlambatan Harian",
            replace_existing=True,
        )

        # 3. Pengiriman reminder pembayaran otomatis harian (pukul 08:00)
        self.scheduler.add_job(
            self._run_daily_reminder_job,
            trigger=CronTrigger(hour=8, minute=0),
            id="daily_reminder_job",
            name="Automatic Payment Reminder (H-3, Overdue, >2 Bulan)",
            replace_existing=True,
        )

        self.scheduler.start()
        self._started = True
        logger.info("APScheduler berhasil dijalankan dengan 3 cron job aktif.")

    def shutdown(self) -> None:
        if self._started:
            self.scheduler.shutdown(wait=False)
            self._started = False
            self.scheduler = BackgroundScheduler(timezone="Asia/Jakarta")
            logger.info("APScheduler dihentikan.")

    def list_jobs(self) -> list[dict[str, Any]]:
        if not self._started:
            return []
        items = []
        for job in self.scheduler.get_jobs():
            items.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "trigger": str(job.trigger),
                    "next_run_time": (
                        job.next_run_time.isoformat() if job.next_run_time else None
                    ),
                    "last_run": self.last_runs.get(job.id),
                }
            )
        return items

    def trigger_job_now(self, job_id: str) -> dict[str, Any]:
        if job_id == "semester_billing_job":
            return self._run_semester_billing_job()
        if job_id == "daily_penalty_job":
            return self._run_daily_penalty_job()
        if job_id == "daily_reminder_job":
            return self._run_daily_reminder_job()
        raise ValueError(f"Job ID '{job_id}' tidak dikenali.")


scheduler_service = SchedulerService()
