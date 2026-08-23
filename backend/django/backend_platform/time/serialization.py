from __future__ import annotations

from datetime import UTC, datetime

from django.utils import timezone


def serialize_utc_instant(value: datetime | None) -> str | None:
    if value is None:
        return None

    normalized = value
    if timezone.is_naive(normalized):
        normalized = timezone.make_aware(normalized, UTC)

    utc_value = normalized.astimezone(UTC)
    return utc_value.isoformat().replace("+00:00", "Z")
