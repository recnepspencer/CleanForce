"""Provider configuration with safe disabled-by-default semantics."""

from __future__ import annotations

from django.conf import settings
from django.utils.module_loading import import_string

from cleanforce_identity.authentication.errors import IdentityProviderConfigurationError
from cleanforce_identity.contracts.providers import (
    IdentityProviderAdapter,
    IdentityProviderProtocol,
    IdentityProviderRuntimeMode,
    IdentityProviderRuntimeProfile,
    IdentityProviderSamlProfile,
)


def build_identity_provider_runtime_profile() -> IdentityProviderRuntimeProfile:
    raw_mode = str(getattr(settings, "IDENTITY_PROVIDER_RUNTIME_MODE", "disabled") or "")
    try:
        runtime_mode = IdentityProviderRuntimeMode(raw_mode.strip().lower() or "disabled")
    except ValueError as exc:
        raise IdentityProviderConfigurationError(
            "IDENTITY_PROVIDER_RUNTIME_MODE must be 'disabled' or 'enabled'."
        ) from exc

    # Disabled is a deliberate inert posture. Do not parse or import any
    # provider-specific configuration while it is selected.
    if runtime_mode is IdentityProviderRuntimeMode.DISABLED:
        return IdentityProviderRuntimeProfile(
            key=str(getattr(settings, "IDENTITY_PROVIDER_KEY", "") or ""),
            mode=runtime_mode,
            base_url=_first_non_empty(
                getattr(settings, "IDENTITY_PROVIDER_BASE_URL", ""),
                getattr(settings, "IDENTITY_PROVIDER_PUBLIC_BASE_URL", ""),
            ),
            service_name=str(
                getattr(settings, "IDENTITY_PROVIDER_SERVICE_NAME", "Identity provider")
            ),
            capabilities=(),
            protocol=IdentityProviderProtocol.SAML,
        )

    raw_protocol = str(getattr(settings, "IDENTITY_PROVIDER_PROTOCOL", "saml") or "")
    try:
        protocol = IdentityProviderProtocol(raw_protocol.strip().lower() or "saml")
    except ValueError as exc:
        raise IdentityProviderConfigurationError(
            "IDENTITY_PROVIDER_PROTOCOL is not supported."
        ) from exc

    return IdentityProviderRuntimeProfile(
        key=str(getattr(settings, "IDENTITY_PROVIDER_KEY", "") or ""),
        mode=runtime_mode,
        base_url=_first_non_empty(
            getattr(settings, "IDENTITY_PROVIDER_BASE_URL", ""),
            getattr(settings, "IDENTITY_PROVIDER_PUBLIC_BASE_URL", ""),
        ),
        service_name=str(getattr(settings, "IDENTITY_PROVIDER_SERVICE_NAME", "Identity provider")),
        capabilities=("browser_login", "metadata", "saml_response"),
        protocol=protocol,
    )


def read_provider_configuration() -> IdentityProviderRuntimeProfile:
    """Return provider posture without activating or contacting a provider."""

    return build_identity_provider_runtime_profile()


def resolve_provider_adapter() -> IdentityProviderAdapter | None:
    """Resolve one consumer-owned adapter only when explicitly configured."""

    if build_identity_provider_runtime_profile().mode is IdentityProviderRuntimeMode.DISABLED:
        return None
    configured = getattr(settings, "IDENTITY_PROVIDER_ADAPTER", "")
    if configured is None or configured == "":
        return None
    if isinstance(configured, str):
        try:
            resolved = import_string(configured.strip())
        except (ImportError, AttributeError, TypeError, ValueError) as exc:
            raise IdentityProviderConfigurationError(
                "IDENTITY_PROVIDER_ADAPTER must resolve to an importable adapter."
            ) from exc
    else:
        resolved = configured
    try:
        adapter = resolved() if isinstance(resolved, type) else resolved
    except TypeError as exc:
        raise IdentityProviderConfigurationError(
            "IDENTITY_PROVIDER_ADAPTER must resolve to a zero-argument adapter."
        ) from exc
    if not callable(getattr(adapter, "map_claims", None)) or not callable(
        getattr(adapter, "resolve_identity", None)
    ):
        raise IdentityProviderConfigurationError(
            "IDENTITY_PROVIDER_ADAPTER must implement map_claims() and resolve_identity()."
        )
    return adapter


def require_provider_adapter() -> IdentityProviderAdapter:
    adapter = resolve_provider_adapter()
    if adapter is None:
        raise IdentityProviderConfigurationError(
            "IDENTITY_PROVIDER_ADAPTER is required when the identity provider is enabled."
        )
    return adapter


def build_identity_provider_saml_profile() -> IdentityProviderSamlProfile:
    runtime_profile = build_identity_provider_runtime_profile()
    if runtime_profile.protocol is not IdentityProviderProtocol.SAML:
        raise IdentityProviderConfigurationError(
            "Identity provider protocol is not SAML, but a SAML runtime profile was requested."
        )
    return _build_saml_profile(runtime_profile)


def _build_saml_profile(
    runtime_profile: IdentityProviderRuntimeProfile,
) -> IdentityProviderSamlProfile:
    prefix = "IDENTITY_PROVIDER_SAML_"
    return IdentityProviderSamlProfile(
        provider_key=runtime_profile.key,
        protocol=runtime_profile.protocol,
        runtime_mode=runtime_profile.mode,
        slo_enabled=bool(getattr(settings, f"{prefix}ENABLE_SLO", False)),
        public_base_url=str(
            getattr(settings, f"{prefix}PUBLIC_BASE_URL", "")
            or getattr(settings, "IDENTITY_PROVIDER_PUBLIC_BASE_URL", "")
        ),
        entity_id=str(getattr(settings, f"{prefix}ENTITY_ID", "")),
        acs_path=str(getattr(settings, f"{prefix}ACS_PATH", "/api/auth/saml/acs")),
        sls_path=str(getattr(settings, f"{prefix}SLS_PATH", "/api/auth/saml/sls")),
        metadata_path=str(getattr(settings, f"{prefix}METADATA_PATH", "/api/auth/saml/metadata")),
        idp_entity_id=str(getattr(settings, f"{prefix}IDP_ENTITY_ID", "")),
        idp_sso_url=str(getattr(settings, f"{prefix}IDP_SSO_URL", "")),
        idp_slo_url=_optional_string(getattr(settings, f"{prefix}IDP_SLO_URL", "")),
        idp_x509cert=str(getattr(settings, f"{prefix}IDP_X509CERT", "")),
        sp_x509cert=str(getattr(settings, f"{prefix}SP_X509CERT", "")),
        sp_private_key=str(getattr(settings, f"{prefix}SP_PRIVATE_KEY", "")),
        email_attribute=str(getattr(settings, f"{prefix}EMAIL_ATTRIBUTE", "email")),
        name_attribute=str(getattr(settings, f"{prefix}NAME_ATTRIBUTE", "name")),
        post_login_redirect=str(getattr(settings, "PLATFORM_DEFAULT_RETURN_URL", "/")),
        post_logout_redirect=str(getattr(settings, "PLATFORM_DEFAULT_RETURN_URL", "/")),
    )


def _first_non_empty(*values: object) -> str | None:
    for value in values:
        text = str(value or "").strip()
        if text:
            return text.rstrip("/")
    return None


def _optional_string(value: object) -> str | None:
    text = str(value or "").strip()
    return text or None
