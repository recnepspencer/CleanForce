from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid4

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.http import HttpRequest
from pydantic import BaseModel

from cleanforce_identity.authentication.contracts import ReauthChallengeProjection
from cleanforce_identity.authentication.errors import (
    InvalidReauthRequestError,
    ReauthChallengeNotFoundError,
    ReauthPasswordVerificationError,
)
from cleanforce_identity.authentication.services.credentials import verify_password
from cleanforce_identity.authentication.services.redirects import (
    resolve_approved_return_url,
)
from cleanforce_identity.models import ReauthChallengeConsumptionRecord
from cleanforce_identity.sessions.errors import InvalidAuthenticatedSessionError
from cleanforce_identity.sessions.facade import read_authenticated_session_state
from cleanforce_identity.users.errors import InactiveIdentityRecordError
from cleanforce_identity.users.selectors.identity_records import (
    resolve_active_identity_record,
)

REAUTH_CHALLENGES_SESSION_KEY = "identity.reauth_challenges"
REAUTH_FRESHNESS_WINDOW = timedelta(minutes=5)
REAUTH_CACHE_KEY_PREFIX = "identity.reauth.challenge"
REAUTH_CONSUME_LOCK_TIMEOUT = 10

logger = logging.getLogger(__name__)


class BrowserReauthChallenge(BaseModel):
    challenge_id: UUID
    actor_user_id: UUID
    actor_subject: str
    actor_email: str
    session_key: str
    meaning: str
    callback_target: str
    status: Literal["pending", "verified", "expired", "failed", "cancelled", "consumed"]
    created_at: datetime
    verified_at: datetime | None = None
    expires_at: datetime


def start_reauth_challenge(
    request: HttpRequest,
    *,
    meaning: str,
    callback_target: str | None = None,
) -> ReauthChallengeProjection:
    session_state, active_identity = _read_authenticated_actor(request)
    challenges = _read_session_challenges(request)

    challenge = BrowserReauthChallenge(
        challenge_id=uuid4(),
        actor_user_id=active_identity.user_id,
        actor_subject=session_state.claims.sub,
        actor_email=session_state.claims.email,
        session_key=_read_request_session_key(request) or "",
        meaning=meaning,
        callback_target=_resolve_callback_target(callback_target),
        status="pending",
        created_at=_utc_now(),
        expires_at=_utc_now() + REAUTH_FRESHNESS_WINDOW,
    )
    challenges[str(challenge.challenge_id)] = challenge
    _write_session_challenges(request, challenges)
    _write_cached_challenge(challenge)
    logger.info(
        "reauth challenge created challenge_id=%s session_key=%s actor_user_id=%s",
        challenge.challenge_id,
        _read_request_session_key(request),
        challenge.actor_user_id,
    )
    return _build_projection(challenge)


def read_reauth_challenge(
    request: HttpRequest,
    *,
    challenge_id: str,
) -> BrowserReauthChallenge:
    _, active_identity = _read_authenticated_actor(request)
    challenges = _read_session_challenges(request)
    challenge = challenges.get(str(challenge_id)) or _read_cached_challenge(str(challenge_id))
    if challenge is None:
        raise ReauthChallengeNotFoundError()
    if challenge.actor_user_id != active_identity.user_id:
        raise ReauthChallengeNotFoundError()
    if challenge.session_key != (_read_request_session_key(request) or ""):
        raise ReauthChallengeNotFoundError()
    return challenge


def read_reauth_challenge_projection(
    request: HttpRequest,
    *,
    challenge_id: str,
) -> ReauthChallengeProjection:
    challenge = read_reauth_challenge(request, challenge_id=str(challenge_id))
    return _build_projection(challenge)


def verify_reauth_with_password(
    request: HttpRequest,
    *,
    challenge_id: str,
    password: str,
) -> ReauthChallengeProjection:
    """Verify a local password against the challenge's server-side actor."""
    challenge_key = str(challenge_id)
    challenge = read_reauth_challenge(request, challenge_id=challenge_key)
    if challenge.status != "pending":
        return _build_projection(challenge)

    now = _utc_now()
    if challenge.expires_at <= now:
        challenge = challenge.model_copy(update={"status": "expired", "expires_at": now})
        _persist_challenge_status(request, challenge_key, challenge)
        raise ReauthPasswordVerificationError(
            "This signature challenge has expired. Refresh the page and try again."
        )

    if not verify_password(challenge.actor_email, password):
        raise ReauthPasswordVerificationError("That password is incorrect.")

    challenge = challenge.model_copy(
        update={
            "status": "verified",
            "verified_at": now,
            "expires_at": now + REAUTH_FRESHNESS_WINDOW,
        },
    )
    _persist_challenge_status(request, challenge_key, challenge)
    return _build_projection(challenge)


def _persist_challenge_status(
    request: HttpRequest,
    challenge_key: str,
    challenge: BrowserReauthChallenge,
) -> None:
    challenges = _read_session_challenges(request)
    challenges[challenge_key] = challenge
    _write_session_challenges(request, challenges)
    _write_cached_challenge(challenge)


def cancel_reauth_challenge(
    request: HttpRequest,
    *,
    challenge_id: str,
) -> ReauthChallengeProjection:
    challenge_key = str(challenge_id)
    challenge = read_reauth_challenge(request, challenge_id=challenge_key)
    if challenge.status == "pending":
        challenge = challenge.model_copy(
            update={
                "status": "cancelled",
                "expires_at": _utc_now(),
            },
        )
        challenges = _read_session_challenges(request)
        challenges[challenge_key] = challenge
        _write_session_challenges(request, challenges)
        _write_cached_challenge(challenge)

    return _build_projection(challenge)


def consume_verified_reauth(
    request: HttpRequest,
    *,
    challenge_id: str,
    meaning: str,
) -> ReauthChallengeProjection:
    """Consume one verified, session-bound reauthentication proof."""

    challenge_key = str(challenge_id)
    lock_key = _build_consume_lock_key(challenge_key)
    if not cache.add(lock_key, "locked", timeout=REAUTH_CONSUME_LOCK_TIMEOUT):
        raise InvalidReauthRequestError("Reauthentication proof is already being consumed.")

    try:
        _, active_identity = _read_authenticated_actor(request)
        challenge = _read_cached_challenge(challenge_key)
        if challenge is None:
            challenge = _read_session_challenges(request).get(challenge_key)
        if challenge is None:
            raise ReauthChallengeNotFoundError()
        if challenge.actor_user_id != active_identity.user_id:
            raise ReauthChallengeNotFoundError()
        if challenge.session_key != (_read_request_session_key(request) or ""):
            raise ReauthChallengeNotFoundError()

        now = _utc_now()
        if challenge.meaning != meaning:
            raise InvalidReauthRequestError(
                "Reauthentication purpose does not match this operation."
            )
        if challenge.status == "consumed":
            raise InvalidReauthRequestError("Reauthentication proof has already been consumed.")
        if challenge.status != "verified":
            raise InvalidReauthRequestError("A verified reauthentication proof is required.")
        if challenge.expires_at <= now:
            expired = challenge.model_copy(update={"status": "expired", "expires_at": now})
            _persist_challenge_status(request, challenge_key, expired)
            raise InvalidReauthRequestError("Reauthentication proof has expired.")

        _record_cross_worker_consumption(challenge)
        consumed = challenge.model_copy(update={"status": "consumed"})
        _persist_challenge_status(request, challenge_key, consumed)
        return _build_projection(consumed)
    finally:
        cache.delete(lock_key)


def _record_cross_worker_consumption(challenge: BrowserReauthChallenge) -> None:
    """Use a database uniqueness boundary; cache locks are only a fast path."""

    try:
        with transaction.atomic():
            ReauthChallengeConsumptionRecord.objects.create(
                challenge_id=challenge.challenge_id,
                actor_user_id=challenge.actor_user_id,
                session_key_digest=_digest_session_key(challenge.session_key),
                meaning=challenge.meaning,
            )
    except IntegrityError as exc:
        raise InvalidReauthRequestError(
            "Reauthentication proof has already been consumed."
        ) from exc


def _digest_session_key(session_key: str) -> str:
    return sha256(session_key.encode("utf-8")).hexdigest()


def _build_projection(
    challenge: BrowserReauthChallenge,
) -> ReauthChallengeProjection:
    return ReauthChallengeProjection(
        challenge_id=str(challenge.challenge_id),
        actor_user_id=str(challenge.actor_user_id),
        meaning=challenge.meaning,
        callback_target=challenge.callback_target,
        status=challenge.status,
        created_at=challenge.created_at,
        verified_at=challenge.verified_at,
        expires_at=challenge.expires_at,
    )


def _resolve_callback_target(raw_callback_target: str | None) -> str:
    return resolve_approved_return_url(
        raw_callback_target,
        fallback=settings.PLATFORM_DEFAULT_RETURN_URL,
    )


def _read_session_challenges(request: HttpRequest) -> dict[str, BrowserReauthChallenge]:
    raw_challenges = request.session.get(REAUTH_CHALLENGES_SESSION_KEY, {})
    if not isinstance(raw_challenges, dict):
        raw_challenges = {}

    now = _utc_now()
    parsed_challenges: dict[str, BrowserReauthChallenge] = {}
    mutated = False
    for challenge_id, raw_challenge in raw_challenges.items():
        if not isinstance(challenge_id, str) or not isinstance(raw_challenge, dict):
            mutated = True
            continue
        try:
            challenge = BrowserReauthChallenge.model_validate(raw_challenge)
        except Exception:
            mutated = True
            continue
        if challenge.expires_at <= now and challenge.status in {"pending", "verified"}:
            challenge = challenge.model_copy(update={"status": "expired", "expires_at": now})
            mutated = True
            _write_cached_challenge(challenge)
        parsed_challenges[challenge_id] = challenge

    if mutated:
        _write_session_challenges(request, parsed_challenges)

    return parsed_challenges


def _write_session_challenges(
    request: HttpRequest,
    challenges: dict[str, BrowserReauthChallenge],
) -> None:
    request.session[REAUTH_CHALLENGES_SESSION_KEY] = {
        challenge_id: challenge.model_dump(mode="json")
        for challenge_id, challenge in challenges.items()
    }


def _write_cached_challenge(challenge: BrowserReauthChallenge) -> None:
    timeout_seconds = max(
        1,
        int((challenge.expires_at - _utc_now()).total_seconds())
        if challenge.expires_at > _utc_now()
        else 1,
    )
    cache.set(
        _build_cache_key(str(challenge.challenge_id)),
        challenge.model_dump(mode="json"),
        timeout=timeout_seconds,
    )


def _read_cached_challenge(challenge_id: str) -> BrowserReauthChallenge | None:
    raw_challenge = cache.get(_build_cache_key(challenge_id))
    if not isinstance(raw_challenge, dict):
        return None
    try:
        challenge = BrowserReauthChallenge.model_validate(raw_challenge)
    except Exception:
        return None
    if challenge.expires_at <= _utc_now() and challenge.status in {"pending", "verified"}:
        challenge = challenge.model_copy(update={"status": "expired", "expires_at": _utc_now()})
        _write_cached_challenge(challenge)
    return challenge


def _build_cache_key(challenge_id: str) -> str:
    return f"{REAUTH_CACHE_KEY_PREFIX}:{challenge_id}"


def _build_consume_lock_key(challenge_id: str) -> str:
    return f"{REAUTH_CACHE_KEY_PREFIX}:consume-lock:{challenge_id}"


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _read_request_session_key(request: HttpRequest) -> str | None:
    return getattr(request.session, "session_key", None)


def _read_authenticated_actor(request: HttpRequest):
    try:
        session_state = read_authenticated_session_state(request)
        return session_state, resolve_active_identity_record(session_state)
    except (InvalidAuthenticatedSessionError, InactiveIdentityRecordError):
        request.session.flush()
        raise
