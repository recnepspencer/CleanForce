"""Optional SAML-extra checks executed from the isolated wheel installation."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from uuid import UUID

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()


class ConsumerAdapter:
    def map_claims(self, claims: Mapping[str, object]):
        from cleanforce_identity.sessions.contracts import ExternalIdentityClaims

        return ExternalIdentityClaims(
            sub=str(claims["sub"]),
            email=str(claims["email"]),
            name=str(claims.get("name") or ""),
        )

    def resolve_identity(self, claims):
        from cleanforce_identity.contracts import IdentityProviderIdentity

        return IdentityProviderIdentity(user_id=UUID(claims.sub))


def main() -> int:
    _assert_optional_dependency_is_installed()
    _assert_strict_metadata_from_consumer_trust()
    _assert_incomplete_trust_fails_without_effects()
    return 0


def _assert_optional_dependency_is_installed() -> None:
    import onelogin

    origin = Path(onelogin.__file__).resolve()
    if not origin.is_relative_to(Path(sys.prefix).resolve()):
        raise AssertionError("python3-saml was not imported from the isolated environment")


def _provider_settings() -> dict[str, object]:
    return {
        "IDENTITY_PROVIDER_RUNTIME_MODE": "enabled",
        "IDENTITY_PROVIDER_PROTOCOL": "saml",
        "IDENTITY_PROVIDER_KEY": "wheel-idp",
        "IDENTITY_PROVIDER_ADAPTER": ConsumerAdapter(),
        "IDENTITY_PROVIDER_SAML_PUBLIC_BASE_URL": "https://consumer.example.test",
        "IDENTITY_PROVIDER_SAML_ENTITY_ID": "https://consumer.example.test/saml",
        "IDENTITY_PROVIDER_SAML_IDP_ENTITY_ID": "https://idp.example.test/saml",
        "IDENTITY_PROVIDER_SAML_IDP_SSO_URL": "https://idp.example.test/sso",
        "IDENTITY_PROVIDER_SAML_IDP_X509CERT": Path("_wheel_consumer_idp_cert.pem").read_text(
            encoding="utf-8"
        ),
    }


def _assert_strict_metadata_from_consumer_trust() -> None:
    from django.test import Client, override_settings

    with override_settings(**_provider_settings()):
        response = Client().get("/api/auth/saml/metadata")
    metadata = response.content.decode("utf-8")
    if response.status_code != 200:
        raise AssertionError(f"SAML metadata failed: {response.status_code} {metadata!r}")
    if 'WantAssertionsSigned="true"' not in metadata:
        raise AssertionError("SAML metadata did not require signed assertions")


def _assert_incomplete_trust_fails_without_effects() -> None:
    from cleanforce_identity.models import PlatformUser
    from django.test import Client, override_settings

    incomplete = _provider_settings()
    incomplete["IDENTITY_PROVIDER_SAML_IDP_X509CERT"] = ""
    before_users = PlatformUser.objects.count()
    client = Client()
    with override_settings(**incomplete):
        response = client.post("/api/auth/login")
    if response.status_code != 500:
        raise AssertionError(f"incomplete SAML trust was not rejected: {response.status_code}")
    if response.json().get("code") != "identity_provider_configuration_invalid":
        raise AssertionError("incomplete SAML trust returned the wrong failure contract")
    if PlatformUser.objects.count() != before_users or client.session.get("identity_subject"):
        raise AssertionError("incomplete SAML trust produced identity effects")


if __name__ == "__main__":
    raise SystemExit(main())
