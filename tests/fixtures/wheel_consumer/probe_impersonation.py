"""Impersonation lifecycle checks for the isolated wheel consumer."""

from __future__ import annotations

from datetime import timedelta


def run_impersonation_check() -> None:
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

    class WheelImpersonationAuthorizer:
        def authorize_impersonation(
            self,
            request: ImpersonationAuthorizationRequest,
        ) -> ImpersonationAuthorization:
            return ImpersonationAuthorization(
                allowed=bool(request.reason.strip()),
                policy_id="wheel-consumer.support-policy",
                evidence=(f"wheel-case:{request.target_user_id}",),
            )

    actor = PlatformUser.objects.create_user("wheel-support@example.com", "correct password")
    target = PlatformUser.objects.create_user("wheel-target@example.com", "target password")
    client = Client()
    login = client.post(
        "/api/auth/password-login",
        {"email": actor.email, "password": "correct password"},
        content_type="application/json",
    )
    if login.status_code != 302:
        raise AssertionError("wheel consumer support-user login failed")

    challenge = client.post(
        "/api/auth/reauth/start?meaning=identity.impersonation.start",
    )
    challenge_id = challenge.json().get("challenge_id")
    if challenge.status_code != 200 or not challenge_id:
        raise AssertionError("wheel consumer reauthentication challenge failed")
    verification = client.post(
        "/api/auth/reauth/verify-password",
        {"challenge_id": challenge_id, "password": "correct password"},
        content_type="application/json",
    )
    if verification.status_code != 200:
        raise AssertionError("wheel consumer reauthentication verification failed")

    with (
        override_settings(IDENTITY_IMPERSONATION_AUTHORIZER=WheelImpersonationAuthorizer()),
        capture_dispatched_jobs(run_jobs=True),
    ):
        started = client.post(
            "/api/auth/impersonation",
            {
                "user_id": str(target.id),
                "reason": "wheel proof",
                "reauth_challenge_id": challenge_id,
            },
            content_type="application/json",
        )
    if started.status_code != 200:
        raise AssertionError(f"wheel consumer impersonation start failed: {started.content!r}")
    session = started.json()["session"]
    if session["actor_id"] != str(actor.id) or session["effective_subject_id"] != str(target.id):
        raise AssertionError("wheel consumer impersonation identity chain was not preserved")
    if not PlatformAuditEventRecord.objects.filter(
        event_key="identity.impersonation.started",
        subject_entity_id=session["session_id"],
    ).exists():
        raise AssertionError("wheel consumer impersonation start was not durably audited")

    with override_settings(IDENTITY_IMPERSONATION_AUTHORIZER=WheelImpersonationAuthorizer()):
        replay = client.post(
            "/api/auth/impersonation",
            {
                "user_id": str(target.id),
                "reason": "replay",
                "reauth_challenge_id": challenge_id,
            },
            content_type="application/json",
        )
    if not 400 <= replay.status_code < 500:
        raise AssertionError("wheel consumer reauthentication proof was reusable")

    current = client.get("/api/auth/impersonation")
    if (
        current.status_code != 200
        or current.json()["session"]["session_id"] != session["session_id"]
    ):
        raise AssertionError("wheel consumer impersonation session could not be read")

    with capture_dispatched_jobs(run_jobs=True):
        ended = client.delete("/api/auth/impersonation")
    if ended.status_code != 200 or ended.json().get("status") != "ended":
        raise AssertionError("wheel consumer impersonation did not end")
    if not PlatformAuditEventRecord.objects.filter(
        event_key="identity.impersonation.ended",
        subject_entity_id=session["session_id"],
    ).exists():
        raise AssertionError("wheel consumer impersonation end was not durably audited")

    request = RequestFactory().get("/")
    SessionMiddleware(lambda _: None).process_request(request)
    request.session.create()
    identity_session = AuthorizationImpersonationSession(
        session_id="wheel-mutation-proof",
        actor_id=str(actor.id),
        effective_subject_id=str(target.id),
        authority_identity_id=str(target.id),
        reason="mutation proof",
        started_at=timezone.now(),
        ends_at=timezone.now() + timedelta(minutes=15),
    )
    request.session["identity_impersonation"] = _sign_impersonation_session(
        request,
        identity_session,
    )
    if read_active_impersonation_session(request) != identity_session:
        raise AssertionError("wheel consumer signed impersonation state could not be read")
    request.session["identity_impersonation"] = request.session["identity_impersonation"][:-1] + "x"
    if read_active_impersonation_session(request) is not None:
        raise AssertionError("wheel consumer accepted mutated impersonation state")
