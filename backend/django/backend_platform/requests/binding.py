from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from django.http import HttpRequest

from backend_platform.requests.contracts import RequestBindingState

IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")
QueryT = TypeVar("QueryT")
PayloadT = TypeVar("PayloadT")


def build_request_binding(
    request: HttpRequest,
    *,
    identity: IdentityT | None = None,
    path: PathT | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> RequestBindingState[IdentityT, PathT, QueryT, PayloadT]:
    from backend_platform.authorization.runtime import read_recorded_boundary_decisions

    return RequestBindingState(
        http_request=request,
        identity=identity,
        path=path,
        query=query,
        payload=payload,
        boundary_decisions=read_recorded_boundary_decisions(request),
    )


def bind_identity(
    request: HttpRequest,
    resolver: Callable[[HttpRequest], IdentityT],
) -> RequestBindingState[IdentityT, None, None, None]:
    return build_request_binding(request, identity=resolver(request))


__all__ = [
    "bind_identity",
    "build_request_binding",
]
