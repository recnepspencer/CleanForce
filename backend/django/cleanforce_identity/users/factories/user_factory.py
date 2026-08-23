from __future__ import annotations

import secrets
from uuid import UUID

from backend_platform.api import injectable
from django.contrib.auth.hashers import make_password  # pyright: ignore[reportUnknownVariableType]

from cleanforce_identity.users.errors import IdentityEmailConflict
from cleanforce_identity.users.models import PlatformUser
from cleanforce_identity.users.repositories.user_repository import UserRepository


@injectable
class UserFactory:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    def create(
        self,
        user_id: UUID,
        email: str,
        full_name: str | None,
        password: str,
        *,
        is_active: bool = True,
    ) -> PlatformUser:
        self._ensure_email_available(email)
        return PlatformUser.objects.create(
            id=user_id,
            email=email,
            full_name=full_name,
            hashed_password=make_password(password),
            is_active=is_active,
        )

    def invite(self, user_id: UUID, email: str, full_name: str) -> PlatformUser:
        self._ensure_email_available(email)
        return PlatformUser.objects.create(
            id=user_id,
            email=email,
            full_name=full_name,
            hashed_password=make_password(secrets.token_urlsafe(8)),
            is_active=True,
        )

    def _ensure_email_available(self, email: str) -> None:
        if self.repository.email_exists(email):
            raise IdentityEmailConflict()


__all__ = ["UserFactory"]
