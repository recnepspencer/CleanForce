from __future__ import annotations

import base64
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from cleanforce_identity.contracts.providers import IdentityProviderIdentity
from cleanforce_identity.models import PlatformUser
from cleanforce_identity.sessions.contracts import ExternalIdentityClaims
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client, override_settings
from lxml import etree
from onelogin.saml2.constants import OneLogin_Saml2_Constants
from onelogin.saml2.utils import OneLogin_Saml2_Utils

_FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "saml"
_IDP_CERT = (_FIXTURE_DIR / "idp-cert.pem").read_text()
_IDP_KEY = (_FIXTURE_DIR / "idp-key.pem").read_text()
_IDP_ENTITY_ID = "https://idp.example.test/saml"
_SP_ENTITY_ID = "https://cleanforce.example.test/saml"
_ACS_URL = "https://cleanforce.example.test/api/auth/saml/acs"
_SAML_SETTINGS = {
    "IDENTITY_PROVIDER_RUNTIME_MODE": "enabled",
    "IDENTITY_PROVIDER_PROTOCOL": "saml",
    "IDENTITY_PROVIDER_KEY": "test-idp",
    "IDENTITY_PROVIDER_ADAPTER": f"{__name__}.ExistingLocalIdentityAdapter",
    "IDENTITY_PROVIDER_SAML_PUBLIC_BASE_URL": "https://cleanforce.example.test",
    "IDENTITY_PROVIDER_SAML_ENTITY_ID": _SP_ENTITY_ID,
    "IDENTITY_PROVIDER_SAML_IDP_ENTITY_ID": _IDP_ENTITY_ID,
    "IDENTITY_PROVIDER_SAML_IDP_SSO_URL": "https://idp.example.test/sso",
    "IDENTITY_PROVIDER_SAML_IDP_X509CERT": _IDP_CERT,
    "IDENTITY_PROVIDER_SAML_EMAIL_ATTRIBUTE": "email",
    "IDENTITY_PROVIDER_SAML_NAME_ATTRIBUTE": "name",
}


class ExistingLocalIdentityAdapter:
    """The consumer-owned mapping required by CleanForce's enabled boundary."""

    def map_claims(self, claims: dict[str, object]) -> ExternalIdentityClaims:
        return ExternalIdentityClaims(
            sub=str(claims["sub"]),
            email=_first_attribute_value(claims["email"]),
            name=_first_attribute_value(claims["name"]),
            provider_subject=str(claims["sub"]),
        )

    def resolve_identity(self, claims: ExternalIdentityClaims) -> IdentityProviderIdentity:
        return IdentityProviderIdentity(user_id=UUID(claims.provider_subject or claims.sub))


def _first_attribute_value(value: object) -> str:
    if isinstance(value, list):
        return str(value[0])
    return str(value)


def _signed_saml_response(
    subject: str,
    *,
    request_id: str,
    tampered: bool = False,
) -> str:
    now = datetime.now(UTC).replace(microsecond=0)
    issue_instant = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    not_before = (now - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    not_on_or_after = (now + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assertion_id = f"_{uuid4().hex}"
    response_id = f"_{uuid4().hex}"
    xml = f"""<samlp:Response xmlns:samlp="{OneLogin_Saml2_Constants.NS_SAMLP}"
    xmlns:saml="{OneLogin_Saml2_Constants.NS_SAML}" ID="{response_id}" Version="2.0"
    IssueInstant="{issue_instant}" Destination="{_ACS_URL}" InResponseTo="{request_id}">
  <saml:Issuer>{_IDP_ENTITY_ID}</saml:Issuer>
  <samlp:Status><samlp:StatusCode Value="{OneLogin_Saml2_Constants.STATUS_SUCCESS}" /></samlp:Status>
  <saml:Assertion ID="{assertion_id}" Version="2.0" IssueInstant="{issue_instant}">
    <saml:Issuer>{_IDP_ENTITY_ID}</saml:Issuer>
    <saml:Subject>
      <saml:NameID Format="{OneLogin_Saml2_Constants.NAMEID_UNSPECIFIED}">{subject}</saml:NameID>
      <saml:SubjectConfirmation Method="{OneLogin_Saml2_Constants.CM_BEARER}">
        <saml:SubjectConfirmationData NotOnOrAfter="{not_on_or_after}" Recipient="{_ACS_URL}"
            InResponseTo="{request_id}" />
      </saml:SubjectConfirmation>
    </saml:Subject>
    <saml:Conditions NotBefore="{not_before}" NotOnOrAfter="{not_on_or_after}">
      <saml:AudienceRestriction><saml:Audience>{_SP_ENTITY_ID}</saml:Audience></saml:AudienceRestriction>
    </saml:Conditions>
    <saml:AuthnStatement AuthnInstant="{issue_instant}" SessionNotOnOrAfter="{not_on_or_after}">
      <saml:AuthnContext>
        <saml:AuthnContextClassRef>{OneLogin_Saml2_Constants.AC_PASSWORD}</saml:AuthnContextClassRef>
      </saml:AuthnContext>
    </saml:AuthnStatement>
    <saml:AttributeStatement xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xmlns:xs="http://www.w3.org/2001/XMLSchema">
      <saml:Attribute Name="email"><saml:AttributeValue xsi:type="xs:string">mapped@example.com</saml:AttributeValue></saml:Attribute>
      <saml:Attribute Name="name"><saml:AttributeValue xsi:type="xs:string">Mapped User</saml:AttributeValue></saml:Attribute>
    </saml:AttributeStatement>
  </saml:Assertion>
</samlp:Response>"""
    document = etree.fromstring(xml.encode())
    assertion = document.xpath("//*[local-name()='Assertion']")[0]
    signed_assertion = OneLogin_Saml2_Utils.add_sign(
        etree.tostring(assertion, encoding="unicode"),
        _IDP_KEY,
        _IDP_CERT,
    )
    document.replace(assertion, etree.fromstring(signed_assertion))
    signed_xml = etree.tostring(document)
    if tampered:
        document = etree.fromstring(signed_xml)
        name_id = document.xpath("//*[local-name()='NameID']")[0]
        name_id.text = f"{subject}-tampered"
        signed_xml = etree.tostring(document)
    return base64.b64encode(signed_xml).decode()


def _begin_saml_login(client: Client) -> str:
    csrf_token = _get_new_csrf_string()
    client.cookies["csrftoken"] = csrf_token
    response = client.post("/api/auth/login", HTTP_X_CSRFTOKEN=csrf_token)
    assert response.status_code == 302
    request_id = client.session.get("identity.saml_request_id")
    assert isinstance(request_id, str) and request_id
    return request_id


@pytest.mark.django_db
@override_settings(**_SAML_SETTINGS)
def test_enabled_acs_accepts_signed_assertion_for_existing_local_identity() -> None:
    user = PlatformUser.objects.create_user("mapped@example.com", "correct password")
    client = Client(enforce_csrf_checks=True)
    pre_auth_session = client.session
    pre_auth_session["pre_auth_marker"] = "preserved"
    pre_auth_session.save()
    pre_authentication_key = client.session.session_key
    request_id = _begin_saml_login(client)

    response = client.post(
        "/api/auth/saml/acs",
        {"SAMLResponse": _signed_saml_response(str(user.id), request_id=request_id)},
    )

    assert response.status_code == 302
    assert response["Location"] == "/"
    assert client.session.session_key != pre_authentication_key
    assert client.session.get("pre_auth_marker") == "preserved"
    assert client.session.get("identity_subject") == str(user.id)
    assert client.session.get("identity_email") == user.email
    assert PlatformUser.objects.count() == 1


@pytest.mark.django_db
@override_settings(**_SAML_SETTINGS)
def test_tampered_saml_assertion_is_rejected_without_session_or_provisioning() -> None:
    user = PlatformUser.objects.create_user("mapped@example.com", "correct password")
    client = Client(enforce_csrf_checks=True)
    pre_auth_session = client.session
    pre_auth_session["pre_auth_marker"] = "preserved"
    pre_auth_session.save()
    pre_authentication_key = client.session.session_key
    before_user_count = PlatformUser.objects.count()
    request_id = _begin_saml_login(client)

    response = client.post(
        "/api/auth/saml/acs",
        {
            "SAMLResponse": _signed_saml_response(
                str(user.id),
                request_id=request_id,
                tampered=True,
            )
        },
    )

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_saml_response"
    assert client.session.session_key == pre_authentication_key
    assert client.session.get("pre_auth_marker") == "preserved"
    assert client.session.get("identity_subject") is None
    assert client.session.get("identity_email") is None
    assert PlatformUser.objects.count() == before_user_count


@pytest.mark.django_db
@override_settings(**_SAML_SETTINGS)
def test_signed_saml_assertion_for_another_request_is_rejected_without_effects() -> None:
    user = PlatformUser.objects.create_user("mapped@example.com", "correct password")
    client = Client(enforce_csrf_checks=True)
    pre_auth_session = client.session
    pre_auth_session["pre_auth_marker"] = "preserved"
    pre_auth_session.save()
    pre_authentication_key = client.session.session_key
    before_user_count = PlatformUser.objects.count()
    _begin_saml_login(client)

    response = client.post(
        "/api/auth/saml/acs",
        {
            "SAMLResponse": _signed_saml_response(
                str(user.id),
                request_id=f"_{uuid4().hex}",
            )
        },
    )

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_saml_response"
    assert client.session.session_key == pre_authentication_key
    assert client.session.get("pre_auth_marker") == "preserved"
    assert client.session.get("identity_subject") is None
    assert client.session.get("identity_email") is None
    assert PlatformUser.objects.count() == before_user_count
