"""Swappable Notification Channels (Email, SMS, Push) simulated via structured application logs."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from app.config import settings

_notif_logger = logging.getLogger("scheduling.notifications")
if not _notif_logger.handlers:
    _notif_logger.setLevel(logging.INFO)
    _log_path = settings.log_dir / "notifications.log"
    _fh = logging.FileHandler(_log_path, encoding="utf-8")
    _fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    _notif_logger.addHandler(_fh)


class NotificationChannel(ABC):
    """Abstract swappable delivery channel interface (Strategy pattern inside Observer)."""

    channel_name: str = "GENERIC"

    @abstractmethod
    def send(
        self,
        *,
        recipient_name: str,
        recipient_contact: str | None,
        recipient_role: str,
        title: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Deliver a notification and return delivery receipt."""


class _LogSimulatedChannel(NotificationChannel):
    """Base simulated channel writing structured JSON delivery logs."""

    def send(
        self,
        *,
        recipient_name: str,
        recipient_contact: str | None,
        recipient_role: str,
        title: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        sent_at = datetime.now(timezone.utc).isoformat()
        payload = {
            "channel": self.channel_name,
            "delivery_status": "SENT",
            "sent_at": sent_at,
            "recipient_role": recipient_role,
            "recipient_name": recipient_name,
            "recipient_contact": recipient_contact,
            "title": title,
            "message": message,
            **(metadata or {}),
        }
        _notif_logger.info(
            "[%s] %s", self.channel_name, json.dumps(payload, ensure_ascii=False)
        )
        return {
            "channel": self.channel_name,
            "delivery_status": "SENT",
            "sent_at": sent_at,
        }


class EmailChannel(_LogSimulatedChannel):
    """Simulated Email notification channel via application log."""

    channel_name = "EMAIL"


class SmsChannel(_LogSimulatedChannel):
    """Simulated SMS notification channel via application log."""

    channel_name = "SMS"


class PushChannel(_LogSimulatedChannel):
    """Simulated Push Notification channel via application log."""

    channel_name = "PUSH"


CHANNEL_REGISTRY: dict[str, type[NotificationChannel]] = {
    "EMAIL": EmailChannel,
    "SMS": SmsChannel,
    "PUSH": PushChannel,
}


def resolve_channel(channel: str | NotificationChannel) -> NotificationChannel:
    """Resolve a channel name ('EMAIL'/'SMS'/'PUSH') or pass through an existing NotificationChannel."""
    if isinstance(channel, NotificationChannel):
        return channel
    cls = CHANNEL_REGISTRY.get(str(channel).upper(), EmailChannel)
    return cls()
