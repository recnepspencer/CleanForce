from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlencode

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect

from cleanforce_identity.authentication.errors import (
    AuthenticationClientError,
    IdentityProviderDisabledError,
    InvalidSamlResponseError,
    MissingSamlSubjectError,
    SamlAuthenticationIncompleteError,
    SamlLoginStartError,
    SamlMetadataBuildError,
)
from cleanforce_identity.authentication.providers.configuration import (
    build_identity_provider_runtime_profile,
    build_identity_provider_saml_profile,
    require_provider_adapter,
)
from cleanforce_identity.contracts.providers import (
    IdentityProviderIdentity,
    IdentityProviderRuntimeMode,
    IdentityProviderSamlProfile,
)

if TYPE_CHECKING:
    from onelogin.saml2.auth import OneLogin_Saml2_Auth

from cleanforce_identity.authentication.services.redirects import (
    resolve_approved_return_url,
)
from cleanforce_identity.authentication.services.saml import (
    build_saml_auth,
    build_service_provider_metadata,
)
from cleanforce_identity.sessions.contracts import (
    AuthenticatedSessionState,
    ExternalIdentityClaims,
)
from cleanforce_identity.sessions.facade import (
    persist_authenticated_session as persist_session_state,
)
from cleanforce_identity.users.errors import InactiveIdentityRecordError
from cleanforce_identity.users.selectors.user_records import read_user_record_by_id

POST_AUTH_REDIRECT_SESSION_KEY = "identity.post_auth_redirect"
SAML_REQUEST_ID_SESSION_KEY = "identity.saml_request_id"


def start_browser_login(request: HttpRequest) -> HttpResponse:
    auth = build_saml_auth(request)
    requested_redirect = _remember_post_auth_redirect(request)
    redirect_url = auth.login(return_to=requested_redirect)
    request_id = auth.get_last_request_id()
    if not redirect_url or not request_id:
        raise SamlLoginStartError()
    request.session[SAML_REQUEST_ID_SESSION_KEY] = request_id
    return redirect(redirect_url)


def complete_browser_login(
    request: HttpRequest,
    *,
    provider_profile: IdentityProviderSamlProfile | None = None,
) -> AuthenticatedSessionState:
    auth = build_saml_auth(request, provider_profile=provider_profile)
    request_id = request.session.pop(SAML_REQUEST_ID_SESSION_KEY, None)
    if not isinstance(request_id, str) or not request_id:
        raise InvalidSamlResponseError("Missing SAML login request correlation.")
    auth.process_response(request_id=request_id)

    errors = auth.get_errors()
    if errors:
        detail = auth.get_last_error_reason() or ", ".join(errors)
        raise InvalidSamlResponseError(detail)
    if not auth.is_authenticated():
        raise SamlAuthenticationIncompleteError()

    claims = _read_claims(auth)
    return AuthenticatedSessionState(claims=claims)


def persist_authenticated_session(
    request: HttpRequest,
    session_state: AuthenticatedSessionState,
) -> None:
    persist_session_state(request, session_state)


def resolve_external_identity_session(
    session_state: AuthenticatedSessionState,
) -> AuthenticatedSessionState:
    """Resolve provider claims into the consumer's canonical local identity."""

    adapter = require_provider_adapter()
    try:
        resolved = IdentityProviderIdentity.model_validate(
            adapter.resolve_identity(session_state.claims)
        )
        user = read_user_record_by_id(resolved.user_id)
    except Http404 as exc:
        raise InvalidSamlResponseError("External identity is not mapped to a local user.") from exc
    except Exception as exc:
        if isinstance(exc, (AuthenticationClientError, InactiveIdentityRecordError)):
            raise
        raise InvalidSamlResponseError("External identity resolution failed.") from exc

    if not user.is_active:
        raise InactiveIdentityRecordError()

    provider_profile = build_identity_provider_runtime_profile()
    provider_subject = session_state.claims.provider_subject or session_state.claims.sub
    return AuthenticatedSessionState(
        claims=ExternalIdentityClaims(
            sub=str(user.id),
            email=user.email,
            name=user.full_name or session_state.claims.name,
            provider_key=provider_profile.key or None,
            provider_subject=provider_subject,
        )
    )


def metadata_response(request: HttpRequest) -> HttpResponse:
    try:
        metadata = build_service_provider_metadata(request)
    except AuthenticationClientError:
        raise
    except Exception as exc:
        raise SamlMetadataBuildError(str(exc)) from exc
    return HttpResponse(metadata, content_type="application/samlmetadata+xml")


def build_post_login_redirect(request: HttpRequest) -> HttpResponse:
    return redirect(_consume_post_auth_redirect(request))


def perform_logout(request: HttpRequest) -> HttpResponse:
    provider_profile = build_identity_provider_saml_profile()
    if provider_profile.runtime_mode is IdentityProviderRuntimeMode.DISABLED:
        raise IdentityProviderDisabledError()
    requested_redirect = _remember_post_auth_redirect(
        request,
        explicit_fallback=provider_profile.post_logout_redirect,
    )

    if not provider_profile.slo_enabled:
        request.session.flush()
        return redirect(requested_redirect)

    require_provider_adapter()
    try:
        from onelogin.saml2.errors import OneLogin_Saml2_Error
    except ModuleNotFoundError as exc:
        raise SamlLoginStartError() from exc

    auth = build_saml_auth(request)

    if request.GET.get("SAMLResponse") or request.GET.get("SAMLRequest"):
        is_logout_response = bool(request.GET.get("SAMLResponse"))
        redirect_url = auth.process_slo(delete_session_cb=request.session.flush)
        errors = auth.get_errors()
        if errors:
            request.session.flush()
            query = urlencode({"next": requested_redirect})
            return redirect(f"{requested_redirect}?{query}")
        if is_logout_response:
            return redirect(requested_redirect or provider_profile.post_logout_redirect)
        return redirect(redirect_url or requested_redirect or provider_profile.post_logout_redirect)

    try:
        redirect_url = auth.logout(return_to=requested_redirect)
    except OneLogin_Saml2_Error:
        request.session.flush()
        query = urlencode({"next": requested_redirect})
        return redirect(f"{requested_redirect}?{query}")

    # RP-initiated SLO is best-effort across the browser/IdP/app chain. Flush the
    # local Django session as soon as we've created the outbound logout request so
    # the app cannot silently remain authenticated if the SLS callback never comes
    # back cleanly.
    request.session.flush()
    return redirect(redirect_url)


def perform_local_logout(request: HttpRequest) -> HttpResponse:
    requested_redirect = resolve_approved_return_url(
        _read_requested_redirect_value(request),
        fallback=settings.PLATFORM_DEFAULT_RETURN_URL,
    )
    request.session.flush()
    return redirect(requested_redirect)


def _read_claims(auth: OneLogin_Saml2_Auth) -> ExternalIdentityClaims:
    attributes = auth.get_attributes()
    subject = auth.get_nameid()
    if not subject:
        raise MissingSamlSubjectError()

    adapter = require_provider_adapter()
    try:
        mapped_claims = adapter.map_claims({"sub": subject, **attributes})
        return ExternalIdentityClaims.model_validate(mapped_claims)
    except Exception as exc:
        raise InvalidSamlResponseError("External identity claim mapping failed.") from exc


def _remember_post_auth_redirect(
    request: HttpRequest,
    *,
    explicit_fallback: str | None = None,
) -> str:
    redirect_url = resolve_approved_return_url(
        _read_requested_redirect_value(request),
        fallback=explicit_fallback or settings.PLATFORM_DEFAULT_RETURN_URL,
    )
    request.session[POST_AUTH_REDIRECT_SESSION_KEY] = redirect_url
    return redirect_url


def _read_requested_redirect_value(request: HttpRequest) -> str | None:
    return (
        request.GET.get("return_to")
        or request.GET.get("next")
        or request.GET.get("RelayState")
        or request.session.get(POST_AUTH_REDIRECT_SESSION_KEY)
    )


def _consume_post_auth_redirect(request: HttpRequest) -> str:
    return resolve_approved_return_url(
        request.session.pop(POST_AUTH_REDIRECT_SESSION_KEY, None),
        fallback=settings.PLATFORM_DEFAULT_RETURN_URL,
    )
