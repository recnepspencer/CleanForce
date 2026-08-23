"""Convenience request bases for identity-bound endpoints."""

from __future__ import annotations

from typing import ClassVar, Generic

from backend_platform.requests.contracts import (
    IdentityT,
    NormalizedT,
    PathT,
    PayloadT,
    QueryT,
    RequestContract,
)


class IdentityRequest(
    RequestContract[IdentityT, None, None, None, NormalizedT], Generic[IdentityT, NormalizedT]
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()


class IdentityPathRequest(
    RequestContract[IdentityT, PathT, None, None, NormalizedT],
    Generic[IdentityT, PathT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True
    requires_path: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def route(self) -> PathT:
        return self.require_path()


class IdentityQueryRequest(
    RequestContract[IdentityT, None, QueryT, None, NormalizedT],
    Generic[IdentityT, QueryT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True
    requires_query: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def filters(self) -> QueryT:
        return self.require_query()


class IdentityPathQueryRequest(
    RequestContract[IdentityT, PathT, QueryT, None, NormalizedT],
    Generic[IdentityT, PathT, QueryT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True
    requires_path: ClassVar[bool] = True
    requires_query: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def route(self) -> PathT:
        return self.require_path()

    @property
    def filters(self) -> QueryT:
        return self.require_query()


class IdentityPayloadRequest(
    RequestContract[IdentityT, None, None, PayloadT, NormalizedT],
    Generic[IdentityT, PayloadT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True
    requires_payload: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def data(self) -> PayloadT:
        return self.require_payload()

    def validated(self) -> PayloadT:
        return self.data


class IdentityQueryPayloadRequest(
    RequestContract[IdentityT, None, QueryT, PayloadT, NormalizedT],
    Generic[IdentityT, QueryT, PayloadT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True
    requires_query: ClassVar[bool] = True
    requires_payload: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def filters(self) -> QueryT:
        return self.require_query()

    @property
    def data(self) -> PayloadT:
        return self.require_payload()

    def validated(self) -> PayloadT:
        return self.data


class IdentityPathPayloadRequest(
    RequestContract[IdentityT, PathT, None, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True
    requires_path: ClassVar[bool] = True
    requires_payload: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def route(self) -> PathT:
        return self.require_path()

    @property
    def data(self) -> PayloadT:
        return self.require_payload()

    def validated(self) -> PayloadT:
        return self.data


class IdentityPathQueryPayloadRequest(
    RequestContract[IdentityT, PathT, QueryT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, QueryT, PayloadT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = True
    requires_identity: ClassVar[bool] = True
    requires_path: ClassVar[bool] = True
    requires_query: ClassVar[bool] = True
    requires_payload: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def route(self) -> PathT:
        return self.require_path()

    @property
    def filters(self) -> QueryT:
        return self.require_query()

    @property
    def data(self) -> PayloadT:
        return self.require_payload()

    def validated(self) -> PayloadT:
        return self.data


__all__ = [
    "IdentityPathPayloadRequest",
    "IdentityPathQueryPayloadRequest",
    "IdentityPathQueryRequest",
    "IdentityPathRequest",
    "IdentityPayloadRequest",
    "IdentityQueryPayloadRequest",
    "IdentityQueryRequest",
    "IdentityRequest",
]
