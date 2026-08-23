from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast
from urllib.parse import urljoin, urlparse

from django.conf import settings
from django.http import HttpRequest

from cleanforce_identity.authentication.errors import (
    IdentityProviderConfigurationError,
    IdentityProviderDisabledError,
)
from cleanforce_identity.authentication.providers.configuration import (
    build_identity_provider_saml_profile,
    require_provider_adapter,
)
from cleanforce_identity.contracts.providers import (
    IdentityProviderRuntimeMode,
    IdentityProviderSamlProfile,
)

if TYPE_CHECKING:
    from onelogin.saml2.auth import OneLogin_Saml2_Auth


def build_saml_auth(
    request: HttpRequest,
    *,
    provider_profile: IdentityProviderSamlProfile | None = None,
) -> OneLogin_Saml2_Auth:
    effective_profile = provider_profile or build_identity_provider_saml_profile()
    _require_enabled_provider(effective_profile)
    require_provider_adapter()
    try:
        from onelogin.saml2.auth import OneLogin_Saml2_Auth
    except ModuleNotFoundError as exc:
        raise IdentityProviderConfigurationError(
            "Install cleanforce-backend-platform[saml] to enable SAML authentication."
        ) from exc

    _validate_required_idp_settings(effective_profile)
    return OneLogin_Saml2_Auth(
        _request_data(request, effective_profile),
        old_settings=build_identity_provider_saml_settings(
            request, provider_profile=effective_profile
        ),
    )


def build_service_provider_metadata(request: HttpRequest) -> str:
    provider_profile = build_identity_provider_saml_profile()
    _require_enabled_provider(provider_profile)
    require_provider_adapter()
    try:
        from onelogin.saml2.settings import OneLogin_Saml2_Settings
    except ModuleNotFoundError as exc:
        raise IdentityProviderConfigurationError(
            "Install cleanforce-backend-platform[saml] to enable SAML metadata."
        ) from exc

    saml_settings = OneLogin_Saml2_Settings(
        settings=build_identity_provider_saml_settings(request, provider_profile=provider_profile),
        sp_validation_only=True,
    )
    saml_settings_any = cast(Any, saml_settings)
    raw_metadata = cast(bytes | str, saml_settings_any.get_sp_metadata())
    metadata = raw_metadata.decode("utf-8") if isinstance(raw_metadata, bytes) else raw_metadata
    raw_errors = cast(list[object], saml_settings_any.validate_metadata(metadata))
    errors = [str(error) for error in raw_errors]
    if errors:
        raise IdentityProviderConfigurationError("Invalid SP metadata: " + ", ".join(errors))
    return metadata


def build_identity_provider_saml_settings(
    request: HttpRequest,
    *,
    provider_profile: IdentityProviderSamlProfile | None = None,
) -> dict[str, Any]:
    provider_profile = provider_profile or build_identity_provider_saml_profile()
    settings_payload: dict[str, Any] = {
        "strict": True,
        "debug": settings.DEBUG,
        "sp": {
            "entityId": provider_profile.entity_id
            or _absolute_url(request, provider_profile.metadata_path, provider_profile),
            "assertionConsumerService": {
                "url": _absolute_url(request, provider_profile.acs_path, provider_profile),
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST",
            },
            "x509cert": provider_profile.sp_x509cert,
            "privateKey": provider_profile.sp_private_key,
        },
        "idp": {
            "entityId": provider_profile.idp_entity_id,
            "singleSignOnService": {
                "url": provider_profile.idp_sso_url,
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
            },
            "x509cert": provider_profile.idp_x509cert,
        },
        "security": {
            "wantXMLValidation": True,
            "wantAssertionsSigned": True,
            "wantMessagesSigned": False,
            "authnRequestsSigned": False,
            "logoutRequestSigned": False,
            "logoutResponseSigned": False,
            "wantAttributeStatement": True,
        },
    }
    if provider_profile.slo_enabled:
        settings_payload["sp"]["singleLogoutService"] = {
            "url": _absolute_url(request, provider_profile.sls_path, provider_profile),
            "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
        }
    if provider_profile.slo_enabled and provider_profile.idp_slo_url:
        settings_payload["idp"]["singleLogoutService"] = {
            "url": provider_profile.idp_slo_url,
            "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
        }
    return settings_payload


def _absolute_url(
    request: HttpRequest,
    path: str,
    provider_profile: IdentityProviderSamlProfile,
) -> str:
    base_url = provider_profile.public_base_url.rstrip("/") + "/"
    return urljoin(base_url, path.lstrip("/"))


def _request_data(
    request: HttpRequest,
    provider_profile: IdentityProviderSamlProfile,
) -> dict[str, Any]:
    public_base_url = urlparse(provider_profile.public_base_url)
    public_scheme = "on" if public_base_url.scheme == "https" else "off"
    public_host = public_base_url.netloc or request.get_host()
    return {
        "https": public_scheme,
        "http_host": public_host,
        "script_name": request.path,
        "get_data": request.GET.dict(),
        "post_data": request.POST.dict(),
        "query_string": request.META.get("QUERY_STRING", ""),
    }


def _validate_required_idp_settings(provider_profile: IdentityProviderSamlProfile) -> None:
    missing = [
        name
        for name, value in (
            ("IDENTITY_PROVIDER_SAML_IDP_ENTITY_ID", provider_profile.idp_entity_id),
            ("IDENTITY_PROVIDER_SAML_IDP_SSO_URL", provider_profile.idp_sso_url),
            ("IDENTITY_PROVIDER_SAML_IDP_X509CERT", provider_profile.idp_x509cert),
        )
        if not value
    ]
    if missing:
        raise IdentityProviderConfigurationError("Missing SAML settings: " + ", ".join(missing))


def _require_enabled_provider(provider_profile: IdentityProviderSamlProfile) -> None:
    if provider_profile.runtime_mode is IdentityProviderRuntimeMode.DISABLED:
        raise IdentityProviderDisabledError()
