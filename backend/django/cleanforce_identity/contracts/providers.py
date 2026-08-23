"""Provider-neutral identity contracts owned by the identity package."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from backend_platform.contracts import StrictContract

from cleanforce_identity.sessions.contracts.identity_claims import (
    ExternalIdentityClaims,
)


class IdentityProviderRuntimeMode(StrEnum):
    DISABLED = "disabled"
    ENABLED = "enabled"


class IdentityProviderProtocol(StrEnum):
    SAML = "saml"


class IdentityProviderRuntimeProfile(StrictContract):
    key: str
    mode: IdentityProviderRuntimeMode
    base_url: str | None = None
    service_name: str | None = None
    capabilities: tuple[str, ...] = ()
    protocol: IdentityProviderProtocol


class IdentityProviderSamlProfile(StrictContract):
    provider_key: str
    protocol: IdentityProviderProtocol = IdentityProviderProtocol.SAML
    runtime_mode: IdentityProviderRuntimeMode
    slo_enabled: bool
    public_base_url: str
    entity_id: str
    acs_path: str
    sls_path: str
    metadata_path: str
    idp_entity_id: str
    idp_sso_url: str
    idp_slo_url: str | None = None
    idp_x509cert: str
    sp_x509cert: str = ""
    sp_private_key: str = ""
    email_attribute: str
    name_attribute: str
    post_login_redirect: str
    post_logout_redirect: str


class IdentityProviderIdentity(StrictContract):
    """Consumer-resolved local identity authority for provider claims."""

    user_id: UUID


class IdentityProviderAdapter(Protocol):
    """Consumer-owned adapter for provider-specific trust and claim mapping."""

    def map_claims(self, claims: Mapping[str, object]) -> ExternalIdentityClaims: ...

    def resolve_identity(self, claims: ExternalIdentityClaims) -> IdentityProviderIdentity: ...


__all__ = [
    "IdentityProviderAdapter",
    "IdentityProviderIdentity",
    "IdentityProviderProtocol",
    "IdentityProviderRuntimeMode",
    "IdentityProviderRuntimeProfile",
    "IdentityProviderSamlProfile",
]
