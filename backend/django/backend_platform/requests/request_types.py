"""Shared request declaration and binding value types."""

from __future__ import annotations

from enum import StrEnum
from typing import Generic, TypeVar

from django.http import HttpRequest
from pydantic import ConfigDict

from backend_platform.authorization.runtime.contracts import AuthorizationDecision
from backend_platform.contracts import StrictContract

IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")
QueryT = TypeVar("QueryT")
PayloadT = TypeVar("PayloadT")


class RequestOperationKind(StrEnum):
    QUERY = "query"
    MUTATION = "mutation"


class RequestBindingState(StrictContract, Generic[IdentityT, PathT, QueryT, PayloadT]):
    http_request: HttpRequest
    identity: IdentityT | None = None
    path: PathT | None = None
    query: QueryT | None = None
    payload: PayloadT | None = None
    boundary_decisions: tuple[AuthorizationDecision, ...] = ()

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        arbitrary_types_allowed=True,
        validate_assignment=True,
    )


__all__ = [
    "RequestBindingState",
    "RequestOperationKind",
]
