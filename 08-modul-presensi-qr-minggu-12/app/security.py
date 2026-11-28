"""Komponen keamanan PBO: Rate Limiter, Validasi Input, dan Geolocation Service."""
from __future__ import annotations

import math
import re
import threading
import time
from collections import deque
from dataclasses import dataclass

from app.exceptions import GeolocationOutOfRangeError, RateLimitExceededError, ValidationInputError

NIM_PATTERN = re.compile(r"^[A-Za-z0-9._-]{4,20}$")
JWT_STRUCTURE_PATTERN = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")


class InputValidator:
    """Validator input keamanan untuk NIM, token JWT, dan koordinat GPS."""

    @staticmethod
    def sanitize_and_validate_nim(nim: str) -> str:
        cleaned = (nim or "").strip()
        if not cleaned:
            raise ValidationInputError("NIM wajib diisi.")
        if not NIM_PATTERN.match(cleaned):
            raise ValidationInputError(
                "Format NIM tidak valid. Gunakan 4-20 karakter alfanumerik tanpa spasi."
            )
        return cleaned

    @staticmethod
    def validate_token_string(token: str) -> str:
        cleaned = (token or "").strip()
        if not cleaned:
            raise ValidationInputError("Token QR wajib diisi.")
        if len(cleaned) > 2048:
            raise ValidationInputError("Panjang token QR melebihi batas maksimum.")
        if not JWT_STRUCTURE_PATTERN.match(cleaned):
            raise ValidationInputError("Format token QR tidak valid (bukan struktur JWT yang sah).")
        return cleaned

    @staticmethod
    def validate_coordinates(
        latitude: float | None, longitude: float | None
    ) -> tuple[float | None, float | None]:
        if latitude is None and longitude is None:
            return None, None
        if latitude is None or longitude is None:
            raise ValidationInputError("Latitude dan longitude harus dikirim berpasangan.")
        if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
            raise ValidationInputError("Koordinat latitude/longitude berada di luar rentang valid.")
        return float(latitude), float(longitude)


@dataclass(frozen=True)
class RateLimitResult:
    """Hasil pemeriksaan kuota rate limiter."""

    allowed: bool
    limit: int
    remaining: int
    reset_after_seconds: int


class RateLimiter:
    """
    Sliding-window rate limiter berbasis memori yang thread-safe
    untuk mencegah spam scan pada endpoint POST /attendance/scan.
    """

    def __init__(self, max_requests: int = 15, window_seconds: int = 60) -> None:
        self._max_requests = max(1, int(max_requests))
        self._window_seconds = max(1, int(window_seconds))
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    @property
    def max_requests(self) -> int:
        return self._max_requests

    @property
    def window_seconds(self) -> int:
        return self._window_seconds

    def configure(self, max_requests: int, window_seconds: int) -> None:
        """Mengubah konfigurasi batas permintaan (berguna untuk testing & runtime tuning)."""
        with self._lock:
            self._max_requests = max(1, int(max_requests))
            self._window_seconds = max(1, int(window_seconds))

    def reset(self) -> None:
        """Mengosongkan seluruh bucket rate limit."""
        with self._lock:
            self._buckets.clear()

    def check_and_consume(self, key: str, now_ts: float | None = None) -> RateLimitResult:
        """Memeriksa kuota untuk kunci tertentu dan melempar RateLimitExceededError jika melampaui."""
        now = time.monotonic() if now_ts is None else now_ts
        window_start = now - self._window_seconds

        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= window_start:
                bucket.popleft()

            if len(bucket) >= self._max_requests:
                retry_after = max(1, int(math.ceil(bucket[0] + self._window_seconds - now)))
                raise RateLimitExceededError(
                    retry_after=retry_after,
                    message=(
                        f"Batas rate limit terlampaui ({self._max_requests} permintaan per "
                        f"{self._window_seconds} detik). Coba lagi dalam {retry_after} detik."
                    ),
                )

            bucket.append(now)
            remaining = max(0, self._max_requests - len(bucket))
            reset_after = max(1, int(math.ceil(bucket[0] + self._window_seconds - now)))
            return RateLimitResult(
                allowed=True,
                limit=self._max_requests,
                remaining=remaining,
                reset_after_seconds=reset_after,
            )


@dataclass(frozen=True)
class GeolocationCheckResult:
    """Hasil validasi geolokasi opsional."""

    status: str  # verified | not_provided | skipped_no_room_coords
    distance_meters: float | None
    max_radius_meters: float | None


class GeolocationService:
    """Service validasi lokasi mahasiswa terhadap koordinat ruang kuliah (opsional)."""

    @staticmethod
    def validate_location(
        *,
        room_lat: float | None,
        room_lng: float | None,
        radius_meters: float,
        require_geolocation: bool,
        student_lat: float | None,
        student_lng: float | None,
    ) -> GeolocationCheckResult:
        lat, lng = InputValidator.validate_coordinates(student_lat, student_lng)

        if lat is None or lng is None:
            if require_geolocation:
                raise GeolocationOutOfRangeError(
                    message="Kelas ini mewajibkan izin lokasi (GPS) aktif saat scan presensi.",
                    details={"required": True},
                )
            return GeolocationCheckResult(
                status="not_provided",
                distance_meters=None,
                max_radius_meters=radius_meters,
            )

        if room_lat is None or room_lng is None:
            return GeolocationCheckResult(
                status="skipped_no_room_coords",
                distance_meters=None,
                max_radius_meters=radius_meters,
            )

        earth_radius = 6_371_000.0
        phi1 = math.radians(room_lat)
        phi2 = math.radians(lat)
        d_phi = math.radians(lat - room_lat)
        d_lam = math.radians(lng - room_lng)
        a = (
            math.sin(d_phi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
        )
        distance = round(earth_radius * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 2)

        if distance > radius_meters:
            raise GeolocationOutOfRangeError(
                message=(
                    f"Lokasi Anda berjarak {distance:.1f} meter dari ruang kuliah "
                    f"(batas maksimum {radius_meters:.0f} meter)."
                ),
                details={
                    "distance_meters": distance,
                    "max_radius_meters": radius_meters,
                },
            )

        return GeolocationCheckResult(
            status="verified",
            distance_meters=distance,
            max_radius_meters=radius_meters,
        )
