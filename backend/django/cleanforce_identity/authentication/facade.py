from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse

from cleanforce_identity.authentication.contracts import (
    PasswordLoginContract,
    PasswordResetCompleteContract,
    PasswordResetCompleteProjection,
    PasswordResetDispatchProjection,
    PasswordResetRequestContract,
    ReauthChallengeProjection,
)
from cleanforce_identity.authentication.errors import (
    InvalidPasswordError,
    PasswordResetUnavailableError,
)
from cleanforce_identity.authentication.services import (
    build_identity_provider_saml_settings,
    build_post_login_redirect,
    cancel_reauth_challenge,
    complete_browser_login,
    metadata_response,
    perform_local_logout,
    perform_logout,
    persist_authenticated_session,
    read_reauth_challenge_projection,
    resolve_external_identity_session,
    start_browser_login,
    start_reauth_challenge,
    verify_reauth_with_password,
)
from cleanforce_identity.authentication.services import (
    consume_verified_reauth as _consume_verified_reauth,
)
from cleanforce_identity.authentication.services.credentials import verify_password
from cleanforce_identity.authentication.services.recovery import (
    complete_password_reset_with_token,
    dispatch_password_reset,
)
from cleanforce_identity.models import PlatformUser
from cleanforce_identity.sessions.contracts import (
    AuthenticatedSessionState,
    ExternalIdentityClaims,
)

logger = logging.getLogger(__name__)


def password_login(request: HttpRequest, data: PasswordLoginContract) -> HttpResponse:
    email = str(data.email).strip().lower()
    if not verify_password(email, data.password):
        raise InvalidPasswordError()
    user = PlatformUser.objects.get(email=email, is_active=True)
    persist_authenticated_session(
        request,
        AuthenticatedSessionState(
            claims=ExternalIdentityClaims(
                sub=str(user.id),
                email=user.email,
                name=user.full_name,
            )
        ),
    )
    return build_post_login_redirect(request)


def begin_browser_login(request: HttpRequest) -> HttpResponse:
    return start_browser_login(request)


def complete_browser_saml_login(request: HttpRequest) -> HttpResponse:
    session_state = complete_browser_login(request)
    persist_authenticated_session(request, resolve_external_identity_session(session_state))
    return build_post_login_redirect(request)


def start_browser_reauth(
    request: HttpRequest,
    *,
    meaning: str,
    callback_target: str | None = None,
) -> ReauthChallengeProjection:
    return start_reauth_challenge(request, meaning=meaning, callback_target=callback_target)


def read_browser_reauth_status(
    request: HttpRequest,
    *,
    challenge_id: str,
) -> ReauthChallengeProjection:
    return read_reauth_challenge_projection(request, challenge_id=challenge_id)


def cancel_browser_reauth(
    request: HttpRequest,
    *,
    challenge_id: str,
) -> ReauthChallengeProjection:
    return cancel_reauth_challenge(request, challenge_id=challenge_id)


def verify_browser_reauth_with_password(
    request: HttpRequest,
    *,
    challenge_id: str,
    password: str,
) -> ReauthChallengeProjection:
    return verify_reauth_with_password(
        request,
        challenge_id=challenge_id,
        password=password,
    )


def consume_browser_reauth(
    request: HttpRequest,
    *,
    challenge_id: str,
    meaning: str,
) -> ReauthChallengeProjection:
    return _consume_verified_reauth(
        request,
        challenge_id=challenge_id,
        meaning=meaning,
    )


def read_service_provider_metadata(request: HttpRequest) -> HttpResponse:
    return metadata_response(request)


def end_browser_session(request: HttpRequest) -> HttpResponse:
    return perform_local_logout(request)


def end_identity_provider_session(request: HttpRequest) -> HttpResponse:
    return perform_logout(request)


def read_identity_provider_saml_settings(request: HttpRequest) -> dict[str, Any]:
    return build_identity_provider_saml_settings(request)


def request_password_reset(data: PasswordResetRequestContract) -> PasswordResetDispatchProjection:
    service_name = getattr(settings, "IDENTITY_PROVIDER_SERVICE_NAME", "identity provider")
    try:
        dispatch_password_reset(data.email)
    except (ImproperlyConfigured, RuntimeError) as exc:
        logger.exception("Password reset request failed for %s", data.email)
        raise PasswordResetUnavailableError() from exc

    return PasswordResetDispatchProjection(
        status="sent",
        message=f"If an account exists, a password reset link has been sent through {service_name}.",
    )


def complete_password_reset(data: PasswordResetCompleteContract) -> PasswordResetCompleteProjection:
    service_name = getattr(settings, "IDENTITY_PROVIDER_SERVICE_NAME", "identity provider")
    try:
        complete_password_reset_with_token(data.email, data.token, data.password)
    except (ImproperlyConfigured, RuntimeError) as exc:
        logger.exception("Password reset completion failed for %s", data.email)
        raise PasswordResetUnavailableError() from exc

    return PasswordResetCompleteProjection(
        status="completed",
        message=f"Your password has been updated through {service_name}.",
    )
