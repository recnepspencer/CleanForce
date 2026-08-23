from __future__ import annotations

import uuid
from datetime import datetime
from uuid import UUID

from django.contrib.auth.hashers import check_password, make_password
from django.db import models


class PlatformUserManager(models.Manager["PlatformUser"]):
    def create_user(self, email: str, password: str | None = None, **extra_fields: object):
        normalized_email = email.strip().lower()
        user = self.model(email=normalized_email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str, **extra_fields: object):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(email, password, **extra_fields)


class PlatformUser(models.Model):
    """The identity package's provider-neutral managed user record."""

    objects: PlatformUserManager = PlatformUserManager()

    USERNAME_FIELD = "email"

    id: UUID
    email: str
    full_name: str | None
    hashed_password: str
    password_reset_version: UUID
    is_active: bool
    is_staff: bool
    is_superuser: bool
    last_login_at: datetime | None

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)  # type: ignore[assignment]
    email = models.EmailField(unique=True)  # type: ignore[assignment]
    full_name = models.CharField(max_length=255, blank=True, null=True)  # type: ignore[assignment]
    hashed_password = models.CharField(max_length=255)  # type: ignore[assignment]
    password_reset_version = models.UUIDField(default=uuid.uuid4, editable=False)  # type: ignore[assignment]
    is_active = models.BooleanField(default=True)  # type: ignore[assignment]
    is_staff = models.BooleanField(default=False)  # type: ignore[assignment]
    is_superuser = models.BooleanField(default=False)  # type: ignore[assignment]
    last_login_at = models.DateTimeField(blank=True, null=True)  # type: ignore[assignment]

    def set_password(self, raw_password: str | None) -> None:
        self.hashed_password = make_password(raw_password)
        self.password_reset_version = uuid.uuid4()

    def check_password(self, raw_password: str) -> bool:
        return check_password(raw_password, self.hashed_password)

    def get_username(self) -> str:
        return self.email

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    class Meta:
        db_table = "platform_users"
        managed = True

    def save(self, *args: object, **kwargs: object) -> None:
        """Rotate reset authority whenever a stored password changes."""
        if not self._state.adding and self.pk is not None:
            previous = (
                type(self)
                .objects.filter(pk=self.pk)
                .values("hashed_password", "password_reset_version")
                .first()
            )
            if previous is not None and previous["hashed_password"] != self.hashed_password:
                if previous["password_reset_version"] == self.password_reset_version:
                    self.password_reset_version = uuid.uuid4()
                update_fields = kwargs.get("update_fields")
                if update_fields is not None and "password_reset_version" not in update_fields:
                    kwargs["update_fields"] = (*update_fields, "password_reset_version")
        super().save(*args, **kwargs)


class ReauthChallengeConsumptionRecord(models.Model):
    """Database authority for one-time reauthentication proof consumption."""

    challenge_id = models.UUIDField(primary_key=True)
    actor_user_id = models.UUIDField()
    session_key_digest = models.CharField(max_length=64)
    meaning = models.CharField(max_length=255)
    consumed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "identity_reauth_consumptions"


class PasswordResetTokenRecord(models.Model):
    """Database authority for one-time password-reset token consumption."""

    token_digest = models.CharField(max_length=64, primary_key=True)
    user_id = models.UUIDField()
    credential_version = models.UUIDField()
    consumed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "identity_password_reset_tokens"
