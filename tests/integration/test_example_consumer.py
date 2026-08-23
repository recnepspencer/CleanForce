from __future__ import annotations

import builtins
from urllib.parse import parse_qs, urlparse

import pytest
from cleanforce_identity.authentication.providers.configuration import (
    build_identity_provider_runtime_profile,
)
from cleanforce_identity.authentication.services.credentials import verify_password
from cleanforce_identity.authentication.services.recovery import (
    complete_password_reset_with_token,
    dispatch_password_reset,
)
from cleanforce_identity.models import PlatformUser
from django.core import mail
from django.test import Client, override_settings


@pytest.mark.django_db
def test_health_endpoint_is_available() -> None:
    response = Client().get("/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "backend-platform"}


def test_identity_provider_is_disabled_without_application_configuration() -> None:
    profile = build_identity_provider_runtime_profile()

    assert profile.mode.value == "disabled"
    assert profile.key == ""
    assert profile.base_url is None


@pytest.mark.django_db
def test_platform_user_manager_hashes_passwords() -> None:
    user = PlatformUser.objects.create_user("User@Example.com", "correct horse")

    assert user.email == "user@example.com"
    assert user.check_password("correct horse")
    assert not user.check_password("wrong password")
    assert verify_password(user.email, "correct horse")


@pytest.mark.django_db
@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PLATFORM_PUBLIC_BASE_URL="https://app.example.test",
    PLATFORM_PASSWORD_RESET_URL="/reset-password",
)
def test_local_password_reset_is_signed_and_single_use() -> None:
    user = PlatformUser.objects.create_user("reset@example.com", "old password")

    dispatch_password_reset(user.email)

    assert len(mail.outbox) == 1
    reset_url = next(
        line.split(": ", 1)[1]
        for line in mail.outbox[0].body.splitlines()
        if line.startswith("Use this link")
    )
    token = parse_qs(urlparse(reset_url).query)["token"][0]

    complete_password_reset_with_token(
        user.email,
        token,
        "new password",
    )
    user.refresh_from_db()

    assert user.check_password("new password")
    with pytest.raises(RuntimeError, match="no longer valid"):
        complete_password_reset_with_token(
            user.email,
            token,
            "another password",
        )


@pytest.mark.django_db
def test_password_login_creates_platform_session() -> None:
    user = PlatformUser.objects.create_user("login@example.com", "correct password")

    client = Client()
    pre_auth_session = client.session
    pre_auth_session["pre_auth_marker"] = "preserved"
    pre_auth_session.save()
    pre_authentication_key = client.session.session_key
    response = client.post(
        "/api/auth/password-login",
        {"email": "login@example.com", "password": "correct password"},
        content_type="application/json",
    )

    assert response.status_code == 302
    assert response["Location"] == "/"
    assert client.session.session_key
    assert client.session.session_key != pre_authentication_key
    assert client.session.get("pre_auth_marker") == "preserved"
    assert client.session.get("identity_email") == "login@example.com"

    user.is_active = False
    user.save(update_fields=["is_active"])
    denied = client.post("/api/auth/reauth/start?meaning=inactive%20session")

    assert 400 <= denied.status_code < 500


@pytest.mark.django_db
def test_local_reauthentication_uses_platform_password_without_saml() -> None:
    PlatformUser.objects.create_user("reauth@example.com", "correct password")

    client = Client()
    login_response = client.post(
        "/api/auth/password-login",
        {"email": "reauth@example.com", "password": "correct password"},
        content_type="application/json",
    )
    assert login_response.status_code == 302

    challenge_response = client.post(
        "/api/auth/reauth/start?meaning=confirm%20a%20sensitive%20action",
    )
    assert challenge_response.status_code == 200
    challenge_id = challenge_response.json()["challenge_id"]

    verify_response = client.post(
        "/api/auth/reauth/verify-password",
        {"challenge_id": challenge_id, "password": "correct password"},
        content_type="application/json",
    )

    assert verify_response.status_code == 200
    assert verify_response.json()["status"] == "verified"


def test_local_logout_does_not_require_optional_saml_package(monkeypatch) -> None:
    real_import = builtins.__import__

    def reject_optional_saml_import(name, *args, **kwargs):
        if name == "onelogin" or name.startswith("onelogin."):
            raise ModuleNotFoundError("optional SAML package intentionally unavailable")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_optional_saml_import)
    response = Client().post("/api/auth/logout")

    assert response.status_code == 302
    assert response["Location"] == "/"
