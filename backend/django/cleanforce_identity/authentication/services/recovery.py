"""Local password recovery with project-owned email delivery."""

from __future__ import annotations

import json
import logging
from hashlib import sha256
from secrets import token_urlsafe
from urllib.parse import urlencode, urlparse

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.html import strip_tags

from cleanforce_identity.models import PasswordResetTokenRecord, PlatformUser

logger = logging.getLogger(__name__)
_PASSWORD_RESET_SALT = "cleanforce.identity.password-reset"


def dispatch_password_reset(email: str) -> None:
    user = PlatformUser.objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is None:
        logger.info("Password reset dispatch skipped for an unknown address")
        return
    token = _issue_password_reset_token(user)
    reset_url = _build_password_reset_url(user.email, token)
    display_name = str(user.full_name or "").strip() or user.email
    send_identity_email(
        to_email=user.email,
        subject="Reset your password",
        body_text=(
            f"Hello {display_name},\n\n"
            f"Use this link to reset your password: {reset_url}\n\n"
            "If you did not request this, you can ignore this message."
        ),
    )


def complete_password_reset_with_token(
    email: str,
    token: str,
    new_password: str,
) -> None:
    user = PlatformUser.objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is None:
        raise RuntimeError("Password reset target was not found.")
    signer = signing.TimestampSigner(salt=_PASSWORD_RESET_SALT)
    try:
        payload = json.loads(
            signer.unsign(
                token,
                max_age=int(getattr(settings, "PLATFORM_PASSWORD_RESET_TIMEOUT", 3600)),
            )
        )
    except (signing.BadSignature, signing.SignatureExpired, ValueError, TypeError) as exc:
        raise RuntimeError("Password reset token is invalid or expired.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("Password reset token payload is invalid.")
    if payload.get("email") != user.email or not isinstance(payload.get("nonce"), str):
        raise RuntimeError("Password reset token is no longer valid.")

    token_digest = _digest_token_nonce(payload["nonce"])
    try:
        with transaction.atomic():
            token_record = PasswordResetTokenRecord.objects.select_for_update().get(pk=token_digest)
            locked_user = PlatformUser.objects.select_for_update().get(pk=user.id)
            if (
                not locked_user.is_active
                or token_record.user_id != locked_user.id
                or token_record.credential_version != locked_user.password_reset_version
                or token_record.consumed_at is not None
            ):
                raise RuntimeError("Password reset token is no longer valid.")
            locked_user.set_password(new_password)
            locked_user.save(update_fields=("hashed_password", "password_reset_version"))
            token_record.consumed_at = timezone.now()
            token_record.save(update_fields=("consumed_at",))
    except (PasswordResetTokenRecord.DoesNotExist, PlatformUser.DoesNotExist) as exc:
        raise RuntimeError("Password reset token is no longer valid.") from exc


def send_identity_email(
    *,
    to_email: str,
    subject: str,
    body_text: str | None = None,
    body_html: str | None = None,
) -> None:
    send_mail(
        subject=subject,
        message=body_text or strip_tags(body_html or ""),
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
        recipient_list=[to_email],
        html_message=body_html,
        fail_silently=False,
    )


def _issue_password_reset_token(user: PlatformUser) -> str:
    nonce = token_urlsafe(32)
    PasswordResetTokenRecord.objects.create(
        token_digest=_digest_token_nonce(nonce),
        user_id=user.id,
        credential_version=user.password_reset_version,
    )
    payload = json.dumps(
        {"email": user.email, "nonce": nonce},
        separators=(",", ":"),
    )
    return signing.TimestampSigner(salt=_PASSWORD_RESET_SALT).sign(payload)


def _digest_token_nonce(nonce: str) -> str:
    return sha256(nonce.encode("utf-8")).hexdigest()


def _build_password_reset_url(email: str, token: str) -> str:
    configured_url = str(getattr(settings, "PLATFORM_PASSWORD_RESET_URL", "/reset-password"))
    parsed = urlparse(configured_url)
    if parsed.scheme and parsed.netloc:
        base_url = configured_url
    else:
        public_base_url = str(getattr(settings, "PLATFORM_PUBLIC_BASE_URL", "")).rstrip("/")
        base_url = f"{public_base_url}{configured_url}" if public_base_url else configured_url
    separator = "&" if "?" in base_url else "?"
    return f"{base_url}{separator}{urlencode({'email': email, 'token': token})}"


__all__ = ["complete_password_reset_with_token", "dispatch_password_reset", "send_identity_email"]
