from __future__ import annotations

from typing import Protocol, cast
from uuid import UUID

from django.shortcuts import get_object_or_404

from cleanforce_identity.users.models import PlatformUser


class PlatformUserRecord(Protocol):
    id: UUID
    email: str
    full_name: str | None
    is_active: bool


def read_user_record_by_email(email: str) -> PlatformUserRecord:
    return cast(PlatformUserRecord, get_object_or_404(PlatformUser, email=email))


def read_user_record_by_id(user_id: UUID) -> PlatformUserRecord:
    return cast(PlatformUserRecord, get_object_or_404(PlatformUser, id=user_id))
