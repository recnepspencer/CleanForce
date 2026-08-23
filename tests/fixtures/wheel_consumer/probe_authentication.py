"""Authentication and provider checks for the isolated wheel consumer."""

from __future__ import annotations

import importlib.util
from urllib.parse import parse_qs, urlparse


def run_provider_configuration_checks(initial_environment_keys: frozenset[str]) -> None:
    _assert_provider_disabled(initial_environment_keys)
    _assert_disabled_provider_routes()
    _assert_unsafe_return_target_is_rejected()
    _assert_optional_saml_is_not_a_base_dependency()


def run_authenticated_checks() -> None:
    _assert_injected_provider_resolution()
    _assert_local_authentication()
    _assert_recovery_is_single_use()
    _assert_deactivated_user_is_denied()


def _assert_provider_disabled(initial_environment_keys: frozenset[str]) -> None:
    from cleanforce_identity.authentication.providers.configuration import (
        build_identity_provider_runtime_profile,
    )

    if any(key.startswith("IDENTITY_PROVIDER_") for key in initial_environment_keys):
        raise AssertionError("provider configuration leaked into the default consumer environment")
    profile = build_identity_provider_runtime_profile()
    if profile.mode.value != "disabled":
        raise AssertionError(f"provider runtime is not disabled by default: {profile.mode.value}")


def _assert_disabled_provider_routes() -> None:
    from django.test import Client, override_settings

    with override_settings(IDENTITY_PROVIDER_RUNTIME_MODE="disabled"):
        client = Client()
        for method, path in (
            (client.post, "/api/auth/login"),
            (client.post, "/api/auth/saml/sls"),
            (client.post, "/api/auth/saml/acs"),
            (client.get, "/api/auth/saml/metadata"),
        ):
            response = method(path, {} if path.endswith("/acs") else None)
            if (
                response.status_code != 503
                or response.json().get("code") != "identity_provider_disabled"
            ):
                raise AssertionError(f"disabled provider route was not inert: {path}")

        local_logout = client.post("/api/auth/logout")
        if local_logout.status_code != 302 or local_logout["Location"] != "/":
            raise AssertionError("local logout was coupled to the disabled provider")


def _assert_unsafe_return_target_is_rejected() -> None:
    from django.test import Client, override_settings

    with override_settings(
        PLATFORM_DEFAULT_RETURN_URL="https://evil.example.test/redirect",
        PLATFORM_ALLOWED_RETURN_ORIGINS=(),
    ):
        response = Client().post(
            "/api/auth/logout",
            {"next": "/\\evil.example.test/path"},
        )
    if response.status_code != 302 or response["Location"] != "/":
        raise AssertionError("hostile return target replaced the safe fallback")


def _assert_optional_saml_is_not_a_base_dependency() -> None:
    if importlib.util.find_spec("onelogin") is not None:
        raise AssertionError("the base wheel unexpectedly installed the optional SAML dependency")


def _assert_injected_provider_resolution() -> None:
    from uuid import UUID

    from cleanforce_identity.authentication.facade import (
        resolve_external_identity_session,
    )
    from cleanforce_identity.authentication.providers.configuration import (
        resolve_provider_adapter,
    )
    from cleanforce_identity.contracts.providers import IdentityProviderIdentity
    from cleanforce_identity.models import PlatformUser
    from cleanforce_identity.sessions.contracts import (
        AuthenticatedSessionState,
        ExternalIdentityClaims,
    )
    from django.test import override_settings

    user = PlatformUser.objects.create_user("wheel-provider@example.com", "correct password")

    class ConsumerAdapter:
        def map_claims(self, claims: dict[str, object]) -> ExternalIdentityClaims:
            return ExternalIdentityClaims(
                sub=str(claims["sub"]),
                email=str(claims["email"]),
                name=str(claims.get("name") or ""),
            )

        def resolve_identity(self, claims: ExternalIdentityClaims) -> IdentityProviderIdentity:
            return IdentityProviderIdentity(user_id=UUID(str(user.id)))

    with override_settings(
        IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
        IDENTITY_PROVIDER_ADAPTER=ConsumerAdapter(),
    ):
        adapter = resolve_provider_adapter()
        if adapter is None:
            raise AssertionError("consumer-injected provider adapter was not resolved")
        mapped = adapter.map_claims(
            {"sub": "provider-subject", "email": user.email, "name": "Provider User"}
        )
        canonical = resolve_external_identity_session(AuthenticatedSessionState(claims=mapped))

    if canonical.claims.sub != str(user.id):
        raise AssertionError("provider claims did not converge on the canonical local user")
    if canonical.claims.provider_subject != "provider-subject":
        raise AssertionError("provider provenance was not preserved separately")


def _assert_local_authentication() -> None:
    from cleanforce_identity.models import PlatformUser
    from django.test import Client

    PlatformUser.objects.create_user("wheel-auth@example.com", "correct password")
    client = Client()
    pre_auth_session = client.session
    pre_auth_session["pre_auth_marker"] = "preserved across authentication"
    pre_auth_session.save()
    pre_authentication_key = client.session.session_key
    login = client.post(
        "/api/auth/password-login",
        {"email": "wheel-auth@example.com", "password": "correct password"},
        content_type="application/json",
    )
    if login.status_code != 302:
        raise AssertionError(f"local password login failed: {login.status_code} {login.content!r}")
    authenticated_session = client.session
    if (
        not authenticated_session.session_key
        or authenticated_session.session_key == pre_authentication_key
    ):
        raise AssertionError("local authentication did not rotate the pre-authentication session")
    if authenticated_session.get("identity_email") != "wheel-auth@example.com":
        raise AssertionError("local authentication did not establish signed session claims")

    challenge = client.post(
        "/api/auth/reauth/start?meaning=wheel%20consumer%20proof",
    )
    if challenge.status_code != 200:
        raise AssertionError(f"reauth challenge failed: {challenge.status_code}")
    verification = client.post(
        "/api/auth/reauth/verify-password",
        {
            "challenge_id": challenge.json()["challenge_id"],
            "password": "correct password",
        },
        content_type="application/json",
    )
    if verification.status_code != 200 or verification.json().get("status") != "verified":
        raise AssertionError(f"local reauthentication failed: {verification.status_code}")

    logout = client.post("/api/auth/logout")
    if logout.status_code != 302 or client.session.get("identity_email") is not None:
        raise AssertionError("local logout did not clear the signed session")


def _assert_recovery_is_single_use() -> None:
    from cleanforce_identity.authentication.services.recovery import (
        complete_password_reset_with_token,
        dispatch_password_reset,
    )
    from cleanforce_identity.models import PlatformUser
    from django.core import mail
    from django.test import override_settings

    user = PlatformUser.objects.create_user("wheel-recovery@example.com", "old password")
    with override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        PLATFORM_PUBLIC_BASE_URL="https://consumer.example.test",
        PLATFORM_PASSWORD_RESET_URL="/reset-password",
    ):
        dispatch_password_reset(user.email)
        if len(mail.outbox) != 1:
            raise AssertionError("password recovery did not deliver one fake message")
        reset_url = next(
            line.split(": ", 1)[1]
            for line in mail.outbox[0].body.splitlines()
            if line.startswith("Use this link")
        )
        token = parse_qs(urlparse(reset_url).query).get("token", [None])[0]
        if token is None:
            raise AssertionError("password recovery message did not contain a token")

        complete_password_reset_with_token(user.email, token, "new password")
        user.refresh_from_db()
        if not user.check_password("new password"):
            raise AssertionError("password recovery did not rotate the password")
        try:
            complete_password_reset_with_token(user.email, token, "another password")
        except RuntimeError:
            return
        raise AssertionError("password recovery token was reusable")


def _assert_deactivated_user_is_denied() -> None:
    from cleanforce_identity.models import PlatformUser
    from django.test import Client

    user = PlatformUser.objects.create_user("wheel-inactive@example.com", "correct password")
    client = Client()
    login = client.post(
        "/api/auth/password-login",
        {"email": user.email, "password": "correct password"},
        content_type="application/json",
    )
    if login.status_code != 302:
        raise AssertionError(
            "active user could not establish the session used for deactivation proof"
        )
    user.is_active = False
    user.save(update_fields=["is_active"])
    existing_session_response = client.post(
        "/api/auth/reauth/start?meaning=inactive-session%20proof",
    )
    if not 400 <= existing_session_response.status_code < 500:
        raise AssertionError(
            "deactivated user was not denied while using an existing session: "
            f"{existing_session_response.status_code}"
        )

    response = Client().post(
        "/api/auth/password-login",
        {"email": user.email, "password": "correct password"},
        content_type="application/json",
    )
    if not 400 <= response.status_code < 500:
        raise AssertionError(f"deactivated user was not denied: {response.status_code}")
