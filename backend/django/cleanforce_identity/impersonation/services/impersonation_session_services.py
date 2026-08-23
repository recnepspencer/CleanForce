from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID, uuid4

from backend_platform.api import BadRequestError, injectable
from backend_platform.authorization import (
    AuthorizationCapabilityDecision,
    AuthorizationCapabilityGrant,
    AuthorizationCapabilityResource,
    AuthorizationImpersonationSession,
    build_identity_authorization_subject_projection,
    current_authorization_scope_id,
    evaluate_projected_capability,
    require_allowed_decision,
)
from django.core import signing
from django.http import HttpRequest
from django.utils import timezone

from cleanforce_identity.authentication.facade import consume_browser_reauth
from cleanforce_identity.contracts import ImpersonationAuthorizationRequest
from cleanforce_identity.impersonation.authorization import authorize_impersonation
from cleanforce_identity.impersonation.contracts import (
    BeginImpersonationContract,
    IdentityImpersonationOperationProjection,
    IdentityImpersonationSessionProjection,
)
from cleanforce_identity.sessions.errors import (
    IdentityAuthenticationRequiredError,
    InvalidAuthenticatedSessionError,
)
from cleanforce_identity.sessions.facade import read_authenticated_session_state
from cleanforce_identity.sessions.session_keys import IMPERSONATION_SESSION_KEY
from cleanforce_identity.users.contracts.identity_records import ActiveIdentityRecord
from cleanforce_identity.users.errors import InactiveIdentityRecordError
from cleanforce_identity.users.selectors.identity_records import (
    resolve_active_identity_record,
)
from cleanforce_identity.users.selectors.user_records import read_user_record_by_id

IMPERSONATION_SIGNING_SALT = "cleanforce.identity.impersonation"
IMPERSONATION_MAX_AGE = timedelta(minutes=15)


@injectable
class ReadImpersonationSessionService:
    def __call__(self, request: HttpRequest) -> IdentityImpersonationSessionProjection:
        return current_impersonation_session(request)


@injectable
class BeginImpersonationSessionService:
    def __call__(
        self,
        request: HttpRequest,
        data: BeginImpersonationContract,
    ) -> IdentityImpersonationSessionProjection:
        return begin_impersonation(request, data)


@injectable
class EndImpersonationSessionService:
    def __call__(self, request: HttpRequest) -> IdentityImpersonationOperationProjection:
        return end_impersonation(request)


def current_impersonation_session(
    request: HttpRequest,
) -> IdentityImpersonationSessionProjection:
    read_actor_identity(request)
    return IdentityImpersonationSessionProjection(
        session=read_active_impersonation_session(request)
    )


def begin_impersonation(
    request: HttpRequest,
    data: BeginImpersonationContract,
) -> IdentityImpersonationSessionProjection:
    actor_identity = read_actor_identity(request)
    target_user_id = _parse_impersonation_target_id(data.user_id)
    target_user = read_user_record_by_id(target_user_id)
    if not target_user.is_active:
        raise InactiveIdentityRecordError()

    current_session = read_active_impersonation_session(request)
    decision = build_impersonation_decision(
        actor_identity=actor_identity,
        target_user_id=str(target_user.id),
        current_session=current_session,
        target_is_active=bool(target_user.is_active),
        reason=data.reason,
    )
    require_allowed_decision(
        decision,
        status_code=403,
        message="Impersonation is not allowed for this request.",
    )

    consume_browser_reauth(
        request,
        challenge_id=data.reauth_challenge_id,
        meaning="identity.impersonation.start",
    )

    started_at = timezone.now()
    ends_at = started_at + IMPERSONATION_MAX_AGE

    impersonation_session = AuthorizationImpersonationSession(
        session_id=str(uuid4()),
        principal_id=str(actor_identity.principal_id or actor_identity.user_id),
        actor_id=str(actor_identity.user_id),
        actor_display_name=_display_name_for_user_id(actor_identity.user_id, actor_identity.email),
        effective_subject_id=str(target_user.id),
        effective_subject_display_name=_display_name_for_user_id(target_user.id, target_user.email),
        authority_identity_id=str(target_user.id),
        authority_scope_id=_authority_scope_id(),
        reason=data.reason.strip(),
        scope_kind="identity",
        scope_id=_authority_scope_id(),
        restrictions=("governance_reauth_required",),
        started_at=started_at,
        ends_at=ends_at,
    )
    request.session[IMPERSONATION_SESSION_KEY] = _sign_impersonation_session(
        request,
        impersonation_session,
    )
    request.session.modified = True
    return IdentityImpersonationSessionProjection(
        session=impersonation_session,
        decision=decision,
    )


def end_impersonation(
    request: HttpRequest,
) -> IdentityImpersonationOperationProjection:
    read_actor_identity(request)
    current_session = read_active_impersonation_session(request)
    if current_session is None:
        return IdentityImpersonationOperationProjection(status="not_impersonating")

    _clear_impersonation_context(request)
    return IdentityImpersonationOperationProjection(
        status="ended",
        session=current_session,
    )


def read_active_impersonation_session(
    request: HttpRequest,
) -> AuthorizationImpersonationSession | None:
    raw_session = request.session.get(IMPERSONATION_SESSION_KEY)
    if raw_session is None:
        return None
    if not isinstance(raw_session, str):
        _clear_impersonation_context(request)
        return None

    try:
        payload = signing.TimestampSigner(salt=IMPERSONATION_SIGNING_SALT).unsign_object(
            raw_session,
            max_age=int(IMPERSONATION_MAX_AGE.total_seconds()),
        )
        if not isinstance(payload, dict) or payload.get("session_key") != _read_session_key(
            request
        ):
            raise signing.BadSignature("Impersonation session is bound to another browser session.")
        raw_identity = payload.get("session")
        if not isinstance(raw_identity, dict):
            raise signing.BadSignature("Impersonation session payload is invalid.")
        identity = AuthorizationImpersonationSession.model_validate(
            _normalize_impersonation_session_payload(raw_identity)
        )
        if identity.ends_at is not None and identity.ends_at <= timezone.now():
            _clear_impersonation_context(request)
            return None
        return identity
    except (signing.BadSignature, signing.SignatureExpired, ValueError, TypeError):
        _clear_impersonation_context(request)
        return None
    except Exception:
        _clear_impersonation_context(request)
        return None


def read_actor_identity(request: HttpRequest) -> ActiveIdentityRecord:
    try:
        session_state = read_authenticated_session_state(request)
        return resolve_active_identity_record(session_state)
    except (
        IdentityAuthenticationRequiredError,
        InvalidAuthenticatedSessionError,
        InactiveIdentityRecordError,
    ):
        request.session.flush()
        raise


def apply_impersonation_to_identity(
    request: HttpRequest,
    actor_identity: ActiveIdentityRecord,
) -> ActiveIdentityRecord:
    impersonation_session = read_active_impersonation_session(request)
    if impersonation_session is None:
        return actor_identity

    effective_user = read_user_record_by_id(impersonation_session.effective_subject_id)
    if not effective_user.is_active:
        _clear_impersonation_context(request)
        raise InactiveIdentityRecordError()

    return ActiveIdentityRecord(
        user_id=effective_user.id,
        email=effective_user.email,
        principal_id=actor_identity.principal_id or actor_identity.user_id,
        actor_user_id=actor_identity.user_id,
        actor_email=actor_identity.email,
        is_impersonating=True,
        impersonation_session_id=impersonation_session.session_id,
        auth_strength=actor_identity.auth_strength,
        purpose_of_use=actor_identity.purpose_of_use,
    )


def _clear_impersonation_context(request: HttpRequest) -> None:
    request.session.pop(IMPERSONATION_SESSION_KEY, None)
    request.session.modified = True


def _sign_impersonation_session(
    request: HttpRequest,
    session: AuthorizationImpersonationSession,
) -> str:
    return signing.TimestampSigner(salt=IMPERSONATION_SIGNING_SALT).sign_object(
        {
            "session_key": _read_session_key(request),
            "session": session.model_dump(mode="json"),
        }
    )


def _read_session_key(request: HttpRequest) -> str:
    return str(getattr(request.session, "session_key", None) or "")


def build_impersonation_decision(
    *,
    actor_identity: ActiveIdentityRecord,
    target_user_id: str,
    current_session: AuthorizationImpersonationSession | None,
    target_is_active: bool,
    reason: str,
) -> AuthorizationCapabilityDecision:
    authority_scope_id = _authority_scope_id()
    permission = authorize_impersonation(
        ImpersonationAuthorizationRequest(
            actor_user_id=actor_identity.user_id,
            target_user_id=UUID(target_user_id),
            reason=reason,
        )
    )
    subject = build_identity_authorization_subject_projection(
        actor_identity,
        purpose_of_use="identity.impersonation.start",
        relationship_facts=(),
    )
    grants = (
        (
            AuthorizationCapabilityGrant(
                grant_id=f"impersonation-policy:{permission.policy_id}:{actor_identity.user_id}",
                capability_key="platform.identity.impersonate",
                scope_kind="identity",
                scope_id=authority_scope_id,
                origin_assignment_ids=permission.evidence,
                origin_kinds=(f"consumer_policy:{permission.policy_id}",),
            ),
        )
        if permission.allowed
        else ()
    )
    return evaluate_projected_capability(
        subject=subject,
        resource=AuthorizationCapabilityResource(
            app_slug="platform",
            resource_type="identity",
            resource_id=target_user_id,
            scope_kind="identity",
            scope_id=authority_scope_id,
            authority_scope_id=authority_scope_id,
            owner_ids=(target_user_id,),
        ),
        capability_key="platform.identity.impersonate",
        grant_projections=grants,
        guard_context={
            "current_impersonation_active": current_session is not None,
            "self_target": str(actor_identity.user_id) == target_user_id,
            "target_active": target_is_active,
        },
        policy_version=permission.policy_id,
    )


def _authority_scope_id() -> str:
    return current_authorization_scope_id()


def _display_name_for_user_id(user_id: UUID | str, fallback_email: str | None = None) -> str:
    user = read_user_record_by_id(user_id)
    full_name = str(getattr(user, "full_name", "") or "").strip()
    if full_name:
        return full_name

    email = str(getattr(user, "email", "") or fallback_email or "").strip()
    return email or str(user_id)


def _parse_impersonation_target_id(raw_user_id: str) -> UUID:
    try:
        return UUID(str(raw_user_id).strip())
    except (TypeError, ValueError) as exc:
        raise BadRequestError(
            "Invalid impersonation target id.",
            code="invalid_impersonation_target_id",
        ) from exc


def _normalize_impersonation_session_payload(raw_session: dict[str, object]) -> dict[str, object]:
    normalized = dict(raw_session)
    scope_kind = normalized.get("scope_kind")
    if isinstance(scope_kind, str):
        normalized["scope_kind"] = str(scope_kind)

    restrictions = normalized.get("restrictions")
    if isinstance(restrictions, list):
        normalized["restrictions"] = tuple(str(value) for value in restrictions)

    for key in ("started_at", "ends_at"):
        value = normalized.get(key)
        if isinstance(value, str):
            normalized[key] = datetime.fromisoformat(value.replace("Z", "+00:00"))

    return normalized


__all__ = [
    "BeginImpersonationSessionService",
    "EndImpersonationSessionService",
    "ReadImpersonationSessionService",
    "apply_impersonation_to_identity",
    "begin_impersonation",
    "build_impersonation_decision",
    "current_impersonation_session",
    "end_impersonation",
    "read_active_impersonation_session",
    "read_actor_identity",
]
