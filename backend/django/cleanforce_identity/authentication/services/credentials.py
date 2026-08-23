"""Local credential verification owned by the identity package."""

from __future__ import annotations

from django.contrib.auth.hashers import check_password

from cleanforce_identity.models import PlatformUser

_DUMMY_PASSWORD_HASH = (
    "pbkdf2_sha256$1000000$cleanforce-dummy$6jI/4z3i9zI4v3R9T3s0v4qgV7n6k1Y6H8cWv5nX8xQ="
)


def verify_password(email: str, password: str) -> bool:
    user = PlatformUser.objects.filter(email=email.strip().lower()).first()
    password_hash = (
        user.hashed_password if user is not None and user.is_active else _DUMMY_PASSWORD_HASH
    )
    password_matches = check_password(password, password_hash)
    return bool(user is not None and user.is_active and password_matches)


__all__ = ["verify_password"]
