from __future__ import annotations

from uuid import UUID

from cleanforce_identity.contracts import ImpersonationAuthorizationRequest
from cleanforce_identity.impersonation.authorization import authorize_impersonation
from django.core.checks import run_checks
from django.test import override_settings


@override_settings(IDENTITY_IMPERSONATION_AUTHORIZER="")
def test_impersonation_is_disabled_without_a_consumer_policy() -> None:
    request = ImpersonationAuthorizationRequest(
        actor_user_id=UUID("a4a95636-89e3-4a1d-a678-e158e2f37ee1"),
        target_user_id=UUID("aefea222-39bb-4cf5-ad1b-391230ee3b80"),
        reason="support",
    )

    decision = authorize_impersonation(request)

    assert not decision.allowed
    assert decision.policy_id == "cleanforce.impersonation.disabled"


@override_settings(IDENTITY_IMPERSONATION_AUTHORIZER=object())
def test_invalid_impersonation_policy_is_reported_by_django_check() -> None:
    errors = run_checks()

    assert any(error.id == "cleanforce_identity.E004" for error in errors)
