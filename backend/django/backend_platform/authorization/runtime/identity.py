"""Identity-neutral extension ports for the platform authorization boundary."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest

from backend_platform.authorization.runtime.extensions import AuthorizationImpersonationSession


class PlatformIdentityContext(Protocol):
    """The identity facts the platform may consume without owning identity."""

    user_id: UUID
    email: str
    principal_id: UUID | None
    actor_user_id: UUID | None
    actor_email: str | None
    is_impersonating: bool
    auth_strength: str | None
    purpose_of_use: str | None


ApiKeyIdentity = tuple[str, str, str | None]
IdentityResolver = Callable[[HttpRequest], PlatformIdentityContext]
ImpersonationResolver = Callable[[HttpRequest], AuthorizationImpersonationSession | None]
IdentityPresenceResolver = Callable[[HttpRequest], bool]
ApiKeyIdentityWriter = Callable[[HttpRequest, ApiKeyIdentity], None]


@dataclass(frozen=True, slots=True)
class IdentityAuthority:
    """Consumer-supplied identity behavior used by platform mechanisms."""

    resolve_identity: IdentityResolver
    read_impersonation_session: ImpersonationResolver
    identity_is_present: IdentityPresenceResolver
    write_api_key_identity: ApiKeyIdentityWriter


_authority: IdentityAuthority | None = None


def configure_identity_authority(authority: IdentityAuthority) -> None:
    """Install one identity adapter and reject accidental replacement."""

    global _authority
    if _authority is not None and _authority != authority:
        raise RuntimeError("The platform identity authority is already configured")
    _authority = authority


def _configured_authority() -> IdentityAuthority:
    if _authority is None:
        raise ImproperlyConfigured(
            "Configure an identity authority before using platform identity boundaries"
        )
    return _authority


def resolve_identity(request: HttpRequest) -> PlatformIdentityContext:
    return _configured_authority().resolve_identity(request)


def read_impersonation_session(request: HttpRequest) -> AuthorizationImpersonationSession | None:
    return _configured_authority().read_impersonation_session(request)


def identity_is_present(request: HttpRequest) -> bool:
    return _configured_authority().identity_is_present(request)


def write_api_key_identity(request: HttpRequest, identity: ApiKeyIdentity) -> None:
    _configured_authority().write_api_key_identity(request, identity)


__all__ = [
    "ApiKeyIdentity",
    "IdentityAuthority",
    "PlatformIdentityContext",
    "configure_identity_authority",
    "identity_is_present",
    "read_impersonation_session",
    "resolve_identity",
    "write_api_key_identity",
]
