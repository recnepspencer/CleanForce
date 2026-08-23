from __future__ import annotations

from uuid import UUID

from backend_platform.api import DependencyLifecycle, injectable
from backend_platform.queries import query as build_query
from django.db.models import Q

from cleanforce_identity.users.errors import IdentityUserNotFound
from cleanforce_identity.users.models import PlatformUser


@injectable(lifecycle=DependencyLifecycle.SINGLETON)
class UserRepository:
    def email_exists(self, email: str, *, exclude_user_id: UUID | None = None) -> bool:
        users = build_query(PlatformUser.objects.all()).where(email=email)
        if exclude_user_id is not None:
            users = users.where(~Q(id=exclude_user_id))
        return users.exists()

    def find_by_email(self, email: str) -> PlatformUser | None:
        return build_query(PlatformUser.objects.all()).where(email=email).maybe_one()

    def require(self, user_id: UUID) -> PlatformUser:
        user = build_query(PlatformUser.objects.all()).where(id=user_id).maybe_one()
        if user is None:
            raise IdentityUserNotFound()
        return user

    def update_fields(self, user_id: UUID, fields: dict[str, object]) -> PlatformUser:
        user = self.require(user_id)
        payload = dict(fields)
        for field, value in payload.items():
            setattr(user, field, value)
        if payload:
            user.save(update_fields=list(payload.keys()))
        return user


__all__ = ["UserRepository"]
