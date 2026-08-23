from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from backend_platform.api import bad_request, define_http_endpoint, response_contract
from django.http import HttpRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from ninja import Router

from cleanforce_identity.authentication.contracts import (
    PasswordLoginContract,
    PasswordResetCompleteContract,
    PasswordResetCompleteProjection,
    PasswordResetDispatchProjection,
    PasswordResetRequestContract,
    ReauthCancelContract,
    ReauthChallengeProjection,
    ReauthVerifyPasswordContract,
)
from cleanforce_identity.authentication.facade import (
    begin_browser_login,
    cancel_browser_reauth,
    complete_browser_saml_login,
    complete_password_reset,
    end_browser_session,
    end_identity_provider_session,
    password_login,
    read_browser_reauth_status,
    read_service_provider_metadata,
    request_password_reset,
    start_browser_reauth,
    verify_browser_reauth_with_password,
)

router = Router(tags=["identity"])


def _csrf_protected(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    protected_endpoint = csrf_protect(endpoint)

    @wraps(endpoint)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return protected_endpoint(*args, **kwargs)

    return wrapper


@_csrf_protected
def login(request: HttpRequest) -> HttpResponse:
    return begin_browser_login(request)


@_csrf_protected
def reauth_start(
    request: HttpRequest,
    meaning: str | None = None,
    callback_target: str | None = None,
) -> ReauthChallengeProjection:
    if not meaning:
        raise bad_request("meaning is required", code="invalid_reauth_request")
    return start_browser_reauth(request, meaning=meaning, callback_target=callback_target)


def reauth_status(
    request: HttpRequest,
    challenge_id: str,
) -> ReauthChallengeProjection:
    return read_browser_reauth_status(request, challenge_id=challenge_id)


@_csrf_protected
def reauth_cancel(
    request: HttpRequest,
    data: ReauthCancelContract,
) -> ReauthChallengeProjection:
    return cancel_browser_reauth(request, challenge_id=data.challenge_id)


@_csrf_protected
def reauth_verify_password(
    request: HttpRequest,
    data: ReauthVerifyPasswordContract,
) -> ReauthChallengeProjection:
    return verify_browser_reauth_with_password(
        request,
        challenge_id=data.challenge_id,
        password=data.password,
    )


@csrf_exempt
def auth_callback(request: HttpRequest) -> HttpResponse:
    return complete_browser_saml_login(request)


@_csrf_protected
def saml_logout_post(request: HttpRequest) -> HttpResponse:
    return end_identity_provider_session(request)


def metadata(request: HttpRequest) -> HttpResponse:
    return read_service_provider_metadata(request)


@_csrf_protected
def logout(request: HttpRequest) -> HttpResponse:
    return end_browser_session(request)


@_csrf_protected
def password_reset_request(
    request: HttpRequest,
    data: PasswordResetRequestContract,
) -> PasswordResetDispatchProjection:
    return request_password_reset(data)


@_csrf_protected
def password_reset_complete(
    request: HttpRequest,
    data: PasswordResetCompleteContract,
) -> PasswordResetCompleteProjection:
    return complete_password_reset(data)


@_csrf_protected
def password_sign_in(
    request: HttpRequest,
    data: PasswordLoginContract,
) -> HttpResponse:
    return password_login(request, data)


define_http_endpoint(router, method="post", path="/auth/login", endpoint=login)
define_http_endpoint(router, method="post", path="/auth/reauth/start", endpoint=reauth_start)
define_http_endpoint(
    router,
    method="get",
    path="/auth/reauth/status",
    endpoint=reauth_status,
    response=response_contract(ReauthChallengeProjection),
)
define_http_endpoint(
    router,
    method="post",
    path="/auth/reauth/cancel",
    endpoint=reauth_cancel,
    response=response_contract(ReauthChallengeProjection),
)
define_http_endpoint(
    router,
    method="post",
    path="/auth/reauth/verify-password",
    endpoint=reauth_verify_password,
    response=response_contract(ReauthChallengeProjection),
)
define_http_endpoint(router, method="post", path="/auth/saml/acs", endpoint=auth_callback)
define_http_endpoint(router, method="post", path="/auth/saml/sls", endpoint=saml_logout_post)
define_http_endpoint(router, method="get", path="/auth/saml/metadata", endpoint=metadata)
define_http_endpoint(router, method="post", path="/auth/logout", endpoint=logout)
define_http_endpoint(
    router,
    method="post",
    path="/auth/password-login",
    endpoint=password_sign_in,
)
define_http_endpoint(
    router,
    method="post",
    path="/auth/password-reset-request",
    endpoint=password_reset_request,
    response=response_contract(PasswordResetDispatchProjection),
)
define_http_endpoint(
    router,
    method="post",
    path="/auth/password-reset-complete",
    endpoint=password_reset_complete,
    response=response_contract(PasswordResetCompleteProjection),
)
