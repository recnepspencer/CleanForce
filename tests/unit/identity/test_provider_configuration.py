from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

import pytest
from cleanforce_identity.authentication.errors import (
    IdentityProviderConfigurationError,
    IdentityProviderDisabledError,
)
from cleanforce_identity.authentication.facade import (
    end_identity_provider_session,
)
from cleanforce_identity.authentication.providers.configuration import (
    require_provider_adapter,
    resolve_provider_adapter,
)
from cleanforce_identity.authentication.services.saml import (
    build_identity_provider_saml_settings,
    build_saml_auth,
    build_service_provider_metadata,
)
from cleanforce_identity.contracts.providers import (
    IdentityProviderIdentity,
    IdentityProviderRuntimeMode,
    IdentityProviderSamlProfile,
)
from cleanforce_identity.sessions.contracts.identity_claims import ExternalIdentityClaims
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, override_settings


class ExampleAdapter:
    def map_claims(self, claims: Mapping[str, object]) -> ExternalIdentityClaims:
        return ExternalIdentityClaims(
            sub=str(claims["sub"]),
            email=str(claims["email"]),
            name=str(claims.get("name") or ""),
        )

    def resolve_identity(self, claims: ExternalIdentityClaims) -> IdentityProviderIdentity:
        return IdentityProviderIdentity(user_id=UUID(int=1))


class NotAnAdapter:
    pass


def test_disabled_provider_does_not_resolve_an_adapter() -> None:
    with override_settings(
        IDENTITY_PROVIDER_RUNTIME_MODE="disabled",
        IDENTITY_PROVIDER_ADAPTER=f"{__name__}.NotAnAdapter",
    ):
        assert resolve_provider_adapter() is None


def test_enabled_malformed_adapter_fails_before_use() -> None:
    with (
        override_settings(
            IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
            IDENTITY_PROVIDER_ADAPTER=f"{__name__}.NotAnAdapter",
        ),
        pytest.raises(IdentityProviderConfigurationError, match="map_claims"),
    ):
        resolve_provider_adapter()


def test_enabled_saml_requires_a_consumer_adapter_before_protocol_loading() -> None:
    with (
        override_settings(
            IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
            IDENTITY_PROVIDER_ADAPTER="",
        ),
        pytest.raises(IdentityProviderConfigurationError, match="IDENTITY_PROVIDER_ADAPTER"),
    ):
        require_provider_adapter()


def test_enabled_saml_fails_before_loading_optional_protocol_package() -> None:
    with (
        override_settings(
            IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
            IDENTITY_PROVIDER_ADAPTER="",
        ),
        pytest.raises(IdentityProviderConfigurationError, match="IDENTITY_PROVIDER_ADAPTER"),
    ):
        build_saml_auth(RequestFactory().get("/api/auth/login"))


def test_enabled_saml_metadata_requires_adapter_before_protocol_loading() -> None:
    with (
        override_settings(
            IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
            IDENTITY_PROVIDER_ADAPTER="",
        ),
        pytest.raises(IdentityProviderConfigurationError, match="IDENTITY_PROVIDER_ADAPTER"),
    ):
        build_service_provider_metadata(RequestFactory().get("/api/auth/saml/metadata"))


def test_slo_logout_requires_adapter_before_protocol_loading() -> None:
    request = RequestFactory().get("/api/auth/logout")
    SessionMiddleware(lambda _: None).process_request(request)

    with (
        override_settings(
            IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
            IDENTITY_PROVIDER_SAML_ENABLE_SLO=True,
            IDENTITY_PROVIDER_ADAPTER="",
        ),
        pytest.raises(IdentityProviderConfigurationError, match="IDENTITY_PROVIDER_ADAPTER"),
    ):
        end_identity_provider_session(request)


def test_disabled_saml_cannot_construct_provider_auth() -> None:
    with (
        override_settings(IDENTITY_PROVIDER_RUNTIME_MODE="disabled"),
        pytest.raises(IdentityProviderDisabledError, match="disabled"),
    ):
        build_saml_auth(RequestFactory().get("/api/auth/login"))


def test_consumer_adapter_maps_provider_claims_to_generic_identity() -> None:
    with override_settings(
        IDENTITY_PROVIDER_RUNTIME_MODE="enabled",
        IDENTITY_PROVIDER_ADAPTER=f"{__name__}.ExampleAdapter",
    ):
        adapter = resolve_provider_adapter()

    assert adapter is not None
    claims = adapter.map_claims(
        {"sub": "provider-123", "email": "person@example.test", "name": "Person"}
    )

    assert claims.email == "person@example.test"
    assert claims.name == "Person"
    assert "company_key" not in claims.model_dump()


def test_saml_protocol_configuration_requires_signed_assertions() -> None:
    profile = IdentityProviderSamlProfile(
        provider_key="consumer-idp",
        runtime_mode=IdentityProviderRuntimeMode.ENABLED,
        slo_enabled=False,
        public_base_url="https://consumer.example.test",
        entity_id="https://consumer.example.test/saml/metadata",
        acs_path="/api/auth/saml/acs",
        sls_path="/api/auth/saml/sls",
        metadata_path="/api/auth/saml/metadata",
        idp_entity_id="https://idp.example.test/metadata",
        idp_sso_url="https://idp.example.test/sso",
        idp_x509cert="consumer-supplied-trust-material",
        email_attribute="mail",
        name_attribute="displayName",
        post_login_redirect="/",
        post_logout_redirect="/",
    )

    payload = build_identity_provider_saml_settings(
        RequestFactory().get("/api/auth/saml/metadata"),
        provider_profile=profile,
    )

    assert payload["strict"] is True
    assert payload["security"]["wantXMLValidation"] is True
    assert payload["security"]["wantAssertionsSigned"] is True
