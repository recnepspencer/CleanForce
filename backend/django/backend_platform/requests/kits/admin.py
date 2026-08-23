from __future__ import annotations

from typing import Generic, TypeVar

from backend_platform.requests.contracts import (
    IdentityPathPayloadRequest,
    IdentityPathQueryRequest,
    IdentityPathRequest,
    IdentityPayloadRequest,
    IdentityQueryRequest,
    IdentityRequest,
    RequestOperationKind,
)

IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")
PayloadT = TypeVar("PayloadT")
QueryT = TypeVar("QueryT")
NormalizedT = TypeVar("NormalizedT")


class AdminCollectionCreateRequest(
    IdentityPayloadRequest[IdentityT, PayloadT, NormalizedT],
    Generic[IdentityT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()


class AdminPathCreateRequest(
    IdentityPathPayloadRequest[IdentityT, PathT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()


class AdminPathUpdateRequest(
    IdentityPathPayloadRequest[IdentityT, PathT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()


class GovernedAdminRequest(
    IdentityRequest[IdentityT, NormalizedT],
    Generic[IdentityT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None and cls.declared_access_visibility() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Governed admin requests must declare access_action or access_visibility.",
                    "type": "missing",
                    "code": "backend_platform.E046",
                }
            )
        return tuple(errors)


class GovernedAdminPathRequest(
    IdentityPathRequest[IdentityT, PathT, NormalizedT],
    Generic[IdentityT, PathT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None and cls.declared_access_visibility() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Governed admin path requests must declare access_action or access_visibility.",
                    "type": "missing",
                    "code": "backend_platform.E046",
                }
            )
        return tuple(errors)


class GovernedAdminQueryCollectionRequest(
    IdentityQueryRequest[IdentityT, QueryT, NormalizedT],
    Generic[IdentityT, QueryT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

    def validated_query(self) -> NormalizedT:
        return self.require_normalized()

    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None and cls.declared_access_visibility() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Governed query requests must declare access_action or access_visibility.",
                    "type": "missing",
                    "code": "backend_platform.E046",
                }
            )
        return tuple(errors)


class GovernedAdminPathQueryRequest(
    IdentityPathQueryRequest[IdentityT, PathT, QueryT, NormalizedT],
    Generic[IdentityT, PathT, QueryT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

    def validated_query(self) -> NormalizedT:
        return self.require_normalized()

    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None and cls.declared_access_visibility() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Governed path query requests must declare access_action or access_visibility.",
                    "type": "missing",
                    "code": "backend_platform.E046",
                }
            )
        return tuple(errors)


class ProtectedAdminCollectionCreateRequest(
    AdminCollectionCreateRequest[IdentityT, PayloadT, NormalizedT],
    Generic[IdentityT, PayloadT, NormalizedT],
):
    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Protected mutation requests must declare access_action.",
                    "type": "missing",
                    "code": "backend_platform.E042",
                }
            )
        return tuple(errors)


class ProtectedAdminPathRequest(
    IdentityPathRequest[IdentityT, PathT, NormalizedT],
    Generic[IdentityT, PathT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Protected mutation requests must declare access_action.",
                    "type": "missing",
                    "code": "backend_platform.E042",
                }
            )
        return tuple(errors)


class ProtectedAdminPathCreateRequest(
    AdminPathCreateRequest[IdentityT, PathT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Protected mutation requests must declare access_action.",
                    "type": "missing",
                    "code": "backend_platform.E042",
                }
            )
        return tuple(errors)


class ProtectedAdminPathUpdateRequest(
    AdminPathUpdateRequest[IdentityT, PathT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Protected mutation requests must declare access_action.",
                    "type": "missing",
                    "code": "backend_platform.E042",
                }
            )
        return tuple(errors)


__all__ = [
    "AdminCollectionCreateRequest",
    "AdminPathCreateRequest",
    "AdminPathUpdateRequest",
    "GovernedAdminPathRequest",
    "GovernedAdminPathQueryRequest",
    "GovernedAdminRequest",
    "GovernedAdminQueryCollectionRequest",
    "ProtectedAdminCollectionCreateRequest",
    "ProtectedAdminPathRequest",
    "ProtectedAdminPathCreateRequest",
    "ProtectedAdminPathUpdateRequest",
]
