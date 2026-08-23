from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import pytest
from cleanforce_identity.authentication.errors import (
    InvalidReauthRequestError,
    InvalidSamlResponseError,
)
from cleanforce_identity.authentication.facade import (
    resolve_external_identity_session,
)
from cleanforce_identity.authentication.services import credentials, reauth
from cleanforce_identity.authentication.services.reauth import (
    REAUTH_CACHE_KEY_PREFIX,
    consume_verified_reauth,
    start_reauth_challenge,
    verify_reauth_with_password,
)
from cleanforce_identity.authentication.services.recovery import (
    complete_password_reset_with_token,
    dispatch_password_reset,
)
from cleanforce_identity.contracts.providers import IdentityProviderIdentity
from cleanforce_identity.facade import apply_api_key_identity
from cleanforce_identity.models import PlatformUser
from cleanforce_identity.sessions.contracts import (
    AuthenticatedSessionState,
    ExternalIdentityClaims,
)
from cleanforce_identity.sessions.facade import read_authenticated_session_state
from cleanforce_identity.users.errors import InactiveIdentityRecordError
from cleanforce_identity.users.selectors.user_projection import (
    resolve_authenticated_user_projection,
)
from django.contrib.sessions.middleware import SessionMiddleware
from django.core import mail, signing
from django.core.cache import cache
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client, RequestFactory, override_settings


class ExistingUserAdapter:
    def map_claims(self, claims: dict[str, object]) -> ExternalIdentityClaims:
        return ExternalIdentityClaims(
            sub=str(claims["sub"]),
            email=str(claims["email"]),
            name=str(claims.get("name") or ""),
        )

    def resolve_identity(self, claims: ExternalIdentityClaims) -> IdentityProviderIdentity:
        return IdentityProviderIdentity(user_id=UUID(claims.provider_subject or claims.sub))


class UnknownIdentityAdapter(ExistingUserAdapter):
    def resolve_identity(self, claims: ExternalIdentityClaims) -> IdentityProviderIdentity:
        del claims
        return IdentityProviderIdentity(user_id=uuid4())


@pytest.mark.django_db
@override_settings(
    IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
    IDENTITY_PROVIDER_ADAPTER=f"{__name__}.ExistingUserAdapter",
)
def test_external_provider_resolution_is_existing_user_only() -> None:
    user = PlatformUser.objects.create_user("mapped@example.com", "correct password")
    provider_claims = AuthenticatedSessionState(
        claims=ExternalIdentityClaims(
            sub="provider-subject",
            email="mapped@example.com",
            name="Provider Name",
            provider_subject=str(user.id),
        )
    )

    canonical = resolve_external_identity_session(provider_claims)

    assert canonical.claims.sub == str(user.id)
    assert canonical.claims.provider_subject == str(user.id)

    user.is_active = False
    user.save(update_fields=["is_active"])
    with pytest.raises(InactiveIdentityRecordError):
        resolve_external_identity_session(provider_claims)
    user.refresh_from_db()
    assert not user.is_active


@pytest.mark.django_db
@override_settings(
    IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
    IDENTITY_PROVIDER_ADAPTER=f"{__name__}.UnknownIdentityAdapter",
)
def test_unknown_provider_identity_cannot_create_or_relink_a_local_user() -> None:
    before = PlatformUser.objects.count()
    provider_claims = AuthenticatedSessionState(
        claims=ExternalIdentityClaims(
            sub="unknown-provider-subject",
            email="unknown-provider@example.com",
            name="Unknown Provider User",
        )
    )

    with pytest.raises(InvalidSamlResponseError):
        resolve_external_identity_session(provider_claims)

    assert PlatformUser.objects.count() == before
    assert not PlatformUser.objects.filter(email=provider_claims.claims.email).exists()


@pytest.mark.django_db
def test_unknown_and_inactive_passwords_use_one_same_dummy_check(monkeypatch) -> None:
    inactive = PlatformUser.objects.create_user("inactive-password@example.com", "password")
    inactive.is_active = False
    inactive.save(update_fields=["is_active"])
    checked_hashes: list[str] = []

    def record_check(password: str, encoded: str) -> bool:
        del password
        checked_hashes.append(encoded)
        return False

    monkeypatch.setattr(credentials, "check_password", record_check)

    assert not credentials.verify_password("missing@example.com", "password")
    assert not credentials.verify_password(inactive.email, "password")
    assert len(checked_hashes) == 2
    assert checked_hashes[0] == checked_hashes[1]


@override_settings(IDENTITY_PROVIDER_RUNTIME_MODE="disabled")
def test_disabled_provider_routes_fail_without_touching_local_logout() -> None:
    client = Client()

    provider_response = client.get("/api/auth/login")
    assert provider_response.status_code == 405

    provider_post_response = client.post("/api/auth/login")
    assert provider_post_response.status_code == 503
    assert provider_post_response.json()["code"] == "identity_provider_disabled"

    sls_response = client.post("/api/auth/saml/sls")
    assert sls_response.status_code == 503
    assert sls_response.json()["code"] == "identity_provider_disabled"

    acs_response = client.post("/api/auth/saml/acs", {})
    assert acs_response.status_code == 503
    assert acs_response.json()["code"] == "identity_provider_disabled"

    metadata_response = client.get("/api/auth/saml/metadata")
    assert metadata_response.status_code == 503
    assert metadata_response.json()["code"] == "identity_provider_disabled"

    local_response = client.post("/api/auth/logout")
    assert local_response.status_code == 302
    assert local_response["Location"] == "/"


@override_settings(
    PLATFORM_DEFAULT_RETURN_URL="https://evil.example.test/redirect",
    PLATFORM_ALLOWED_RETURN_ORIGINS=(),
)
def test_invalid_return_targets_cannot_replace_the_safe_fallback() -> None:
    response = Client().post(
        "/api/auth/logout",
        {"next": "https://evil.example.test/redirect"},
    )

    assert response.status_code == 302
    assert response["Location"] == "/"

    hostile_path = Client().post(
        "/api/auth/logout",
        {"next": "/\\evil.example.test/path"},
    )
    assert hostile_path.status_code == 302
    assert hostile_path["Location"] == "/"


@pytest.mark.django_db
def test_reauthentication_proof_is_session_bound_and_single_use(monkeypatch) -> None:
    PlatformUser.objects.create_user("reauth-proof@example.com", "correct password")
    client = Client()
    login_response = client.post(
        "/api/auth/password-login",
        {"email": "reauth-proof@example.com", "password": "correct password"},
        content_type="application/json",
    )
    assert login_response.status_code == 302

    request = RequestFactory().get("/")
    request.session = client.session
    challenge = start_reauth_challenge(request, meaning="identity.impersonation.start")
    verified = verify_reauth_with_password(
        request,
        challenge_id=challenge.challenge_id,
        password="correct password",
    )
    assert verified.status == "verified"

    lock_key = f"{REAUTH_CACHE_KEY_PREFIX}:consume-lock:{challenge.challenge_id}"
    assert cache.add(lock_key, "held", timeout=10)
    with pytest.raises(InvalidReauthRequestError, match="already being consumed"):
        consume_verified_reauth(
            request,
            challenge_id=challenge.challenge_id,
            meaning="identity.impersonation.start",
        )
    cache.delete(lock_key)

    monkeypatch.setattr(reauth.cache, "add", lambda *args, **kwargs: True)

    consumed = consume_verified_reauth(
        request,
        challenge_id=challenge.challenge_id,
        meaning="identity.impersonation.start",
    )
    assert consumed.status == "consumed"

    with pytest.raises(InvalidReauthRequestError, match="already been consumed"):
        consume_verified_reauth(
            request,
            challenge_id=challenge.challenge_id,
            meaning="identity.impersonation.start",
        )


@pytest.mark.django_db
def test_identity_projection_and_api_key_claims_use_the_canonical_subject() -> None:
    user = PlatformUser.objects.create_user("canonical@example.com", "correct password")
    state = AuthenticatedSessionState(
        claims=ExternalIdentityClaims(
            sub=str(user.id),
            email="stale-attacker@example.com",
            name="Stale Name",
        )
    )

    projection = resolve_authenticated_user_projection(state)

    assert projection.id == user.id
    assert projection.email == user.email

    request = RequestFactory().get("/")
    SessionMiddleware(lambda _: None).process_request(request)
    request.session.create()
    apply_api_key_identity(
        request,
        (str(user.id), "stale-attacker@example.com", "Stale Name"),
    )

    persisted = read_authenticated_session_state(request)
    assert persisted.claims.sub == str(user.id)
    assert persisted.claims.email == user.email
    assert persisted.claims.name == user.full_name


@pytest.mark.django_db
def test_session_mutations_require_csrf_and_are_not_available_as_get() -> None:
    client = Client(enforce_csrf_checks=True)
    protected_posts = (
        ("/api/auth/login", None),
        ("/api/auth/reauth/start?meaning=test", None),
        ("/api/auth/saml/sls", None),
        ("/api/auth/logout", None),
        ("/api/auth/password-login", {"email": "user@example.com", "password": "password"}),
        ("/api/auth/password-reset-request", {"email": "user@example.com"}),
        (
            "/api/auth/password-reset-complete",
            {"email": "user@example.com", "token": "invalid-token", "password": "new password"},
        ),
        (
            "/api/auth/impersonation",
            {"user_id": "not-a-user", "reason": "test", "reauth_challenge_id": "challenge"},
        ),
    )

    for path, data in protected_posts:
        response = client.post(path, data or {}, content_type="application/json")
        assert response.status_code == 403, path

    for path in (
        "/api/auth/login",
        "/api/auth/reauth/start?meaning=test",
        "/api/auth/saml/sls",
        "/api/auth/logout",
    ):
        assert client.get(path).status_code == 405

    csrf_token = _get_new_csrf_string()
    client.cookies["csrftoken"] = csrf_token
    user = PlatformUser.objects.create_user("csrf-login@example.com", "correct password")
    response = client.post(
        "/api/auth/password-login",
        {"email": user.email, "password": "correct password"},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )
    assert response.status_code == 302


@pytest.mark.django_db
@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PLATFORM_PASSWORD_RESET_TIMEOUT=3600,
)
def test_password_reset_token_is_signed_opaque_expiring_and_single_use() -> None:
    user = PlatformUser.objects.create_user("reset-security@example.com", "old password")
    dispatch_password_reset(user.email)
    reset_url = next(
        line.split(": ", 1)[1]
        for line in mail.outbox[0].body.splitlines()
        if line.startswith("Use this link")
    )
    token = parse_qs(urlparse(reset_url).query)["token"][0]

    payload = json.loads(
        signing.TimestampSigner(salt="cleanforce.identity.password-reset").unsign(token)
    )
    assert set(payload) == {"email", "nonce"}
    assert user.hashed_password not in token

    complete_password_reset_with_token(user.email, token, "new password")
    with pytest.raises(RuntimeError, match="no longer valid"):
        complete_password_reset_with_token(user.email, token, "another password")

    with override_settings(PLATFORM_PASSWORD_RESET_TIMEOUT=-1):
        dispatch_password_reset(user.email)
        reset_url = next(
            line.split(": ", 1)[1]
            for line in mail.outbox[-1].body.splitlines()
            if line.startswith("Use this link")
        )
        expired_token = parse_qs(urlparse(reset_url).query)["token"][0]
        with pytest.raises(RuntimeError, match="invalid or expired"):
            complete_password_reset_with_token(user.email, expired_token, "third password")


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
def test_password_reset_token_is_invalidated_by_credential_changes() -> None:
    user = PlatformUser.objects.create_user("reset-credential@example.com", "old password")
    dispatch_password_reset(user.email)
    reset_url = next(
        line.split(": ", 1)[1]
        for line in mail.outbox[0].body.splitlines()
        if line.startswith("Use this link")
    )
    token = parse_qs(urlparse(reset_url).query)["token"][0]

    user.set_password("changed password")
    user.save(update_fields=("hashed_password", "password_reset_version"))

    with pytest.raises(RuntimeError, match="no longer valid"):
        complete_password_reset_with_token(user.email, token, "new password")
