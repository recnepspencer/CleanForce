from __future__ import annotations

from datetime import timedelta

import pytest
from backend_platform.authorization import AuthorizationImpersonationSession
from backend_platform.jobs import capture_dispatched_jobs
from backend_platform.models import PlatformAuditEventRecord
from cleanforce_identity.contracts import (
    ImpersonationAuthorization,
    ImpersonationAuthorizationRequest,
)
from cleanforce_identity.impersonation.services.impersonation_session_services import (
    _sign_impersonation_session,
    read_active_impersonation_session,
)
from cleanforce_identity.models import PlatformUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import Client, RequestFactory, override_settings
from django.utils import timezone


class AllowSupportImpersonation:
    def authorize_impersonation(
        self,
        request: ImpersonationAuthorizationRequest,
    ) -> ImpersonationAuthorization:
        return ImpersonationAuthorization(
            allowed=bool(request.reason.strip()),
            policy_id="tests.support-impersonation",
            evidence=(f"support-case:{request.target_user_id}",),
        )


@pytest.mark.django_db
@override_settings(IDENTITY_IMPERSONATION_AUTHORIZER="")
def test_django_superuser_does_not_implicitly_authorize_impersonation() -> None:
    actor = PlatformUser.objects.create_superuser("owner@example.com", "correct password")
    target = PlatformUser.objects.create_user("target-denied@example.com", "target password")
    client = Client()
    login = client.post(
        "/api/auth/password-login",
        {"email": actor.email, "password": "correct password"},
        content_type="application/json",
    )
    assert login.status_code == 302

    response = client.post(
        "/api/auth/impersonation",
        {
            "user_id": str(target.id),
            "reason": "no consumer policy",
            "reauth_challenge_id": "not-consumed-before-permission",
        },
        content_type="application/json",
    )

    assert response.status_code == 403
    assert "identity_impersonation" not in client.session


@pytest.mark.django_db
@override_settings(IDENTITY_IMPERSONATION_AUTHORIZER=f"{__name__}.AllowSupportImpersonation")
def test_impersonation_requires_fresh_reauth_and_preserves_actor_subject() -> None:
    actor = PlatformUser.objects.create_user("support@example.com", "correct password")
    target = PlatformUser.objects.create_user("target@example.com", "target password")
    client = Client()
    login = client.post(
        "/api/auth/password-login",
        {"email": actor.email, "password": "correct password"},
        content_type="application/json",
    )
    assert login.status_code == 302

    challenge = client.post(
        "/api/auth/reauth/start?meaning=identity.impersonation.start",
    )
    assert challenge.status_code == 200
    challenge_id = challenge.json()["challenge_id"]
    verification = client.post(
        "/api/auth/reauth/verify-password",
        {"challenge_id": challenge_id, "password": "correct password"},
        content_type="application/json",
    )
    assert verification.status_code == 200

    with capture_dispatched_jobs(run_jobs=True):
        started = client.post(
            "/api/auth/impersonation",
            {
                "user_id": str(target.id),
                "reason": "support",
                "reauth_challenge_id": challenge_id,
            },
            content_type="application/json",
        )
    assert started.status_code == 200, started.content
    session = started.json()["session"]
    assert session["actor_id"] == str(actor.id)
    assert session["effective_subject_id"] == str(target.id)
    assert PlatformAuditEventRecord.objects.filter(
        event_key="identity.impersonation.started",
        subject_entity_id=session["session_id"],
    ).exists()

    current = client.get("/api/auth/impersonation")
    assert current.status_code == 200
    assert current.json()["session"]["session_id"] == session["session_id"]

    replay = client.post(
        "/api/auth/impersonation",
        {
            "user_id": str(target.id),
            "reason": "support again",
            "reauth_challenge_id": challenge_id,
        },
        content_type="application/json",
    )
    assert 400 <= replay.status_code < 500

    with capture_dispatched_jobs(run_jobs=True):
        ended = client.delete("/api/auth/impersonation")
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"
    assert PlatformAuditEventRecord.objects.filter(
        event_key="identity.impersonation.ended",
        subject_entity_id=session["session_id"],
    ).exists()


@pytest.mark.django_db
def test_impersonation_payload_is_signed_and_session_bound() -> None:
    request = RequestFactory().get("/")
    SessionMiddleware(lambda _: None).process_request(request)
    request.session.create()
    identity_session = AuthorizationImpersonationSession(
        session_id="session-1",
        actor_id="actor-1",
        effective_subject_id="subject-1",
        authority_identity_id="identity-1",
        reason="support",
    )
    request.session["identity_impersonation"] = _sign_impersonation_session(
        request,
        identity_session,
    )

    assert read_active_impersonation_session(request) == identity_session

    request.session["identity_impersonation"] = request.session["identity_impersonation"][:-1] + "x"
    assert read_active_impersonation_session(request) is None
    assert "identity_impersonation" not in request.session

    request.session["identity_impersonation"] = _sign_impersonation_session(
        request,
        identity_session.model_copy(update={"ends_at": timezone.now() - timedelta(seconds=1)}),
    )
    assert read_active_impersonation_session(request) is None
