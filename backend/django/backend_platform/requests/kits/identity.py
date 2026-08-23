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


class IdentityCollectionCreateRequest(
    IdentityPayloadRequest[IdentityT, PayloadT, NormalizedT],
    Generic[IdentityT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()


class IdentityPathCreateRequest(
    IdentityPathPayloadRequest[IdentityT, PathT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()


class IdentityPathUpdateRequest(
    IdentityPathPayloadRequest[IdentityT, PathT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()


class IdentityQueryCollectionRequest(
    IdentityQueryRequest[IdentityT, QueryT, NormalizedT],
    Generic[IdentityT, QueryT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

    def validated_query(self) -> NormalizedT:
        return self.require_normalized()


class GovernedIdentityRequest(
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
                    "msg": "Governed requests must declare access_action or access_visibility.",
                    "type": "missing",
                    "code": "backend_platform.E046",
                }
            )
        return tuple(errors)


class GovernedIdentityPathRequest(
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
                    "msg": "Governed path requests must declare access_action or access_visibility.",
                    "type": "missing",
                    "code": "backend_platform.E046",
                }
            )
        return tuple(errors)


class GovernedIdentityQueryRequest(
    IdentityQueryRequest[IdentityT, QueryT, NormalizedT],
    Generic[IdentityT, QueryT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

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


class GovernedIdentityQueryCollectionRequest(
    GovernedIdentityQueryRequest[IdentityT, QueryT, NormalizedT],
    Generic[IdentityT, QueryT, NormalizedT],
):
    def validated_query(self) -> NormalizedT:
        return self.require_normalized()


class GovernedIdentityPathQueryRequest(
    IdentityPathQueryRequest[IdentityT, PathT, QueryT, NormalizedT],
    Generic[IdentityT, PathT, QueryT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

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


class GovernedIdentityPathPayloadRequest(
    IdentityPathPayloadRequest[IdentityT, PathT, PayloadT, NormalizedT],
    Generic[IdentityT, PathT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.QUERY

    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        errors = list(super().validate_declaration())
        if cls.declared_access_action() is None and cls.declared_access_visibility() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Governed path payload requests must declare access_action or access_visibility.",
                    "type": "missing",
                    "code": "backend_platform.E046",
                }
            )
        return tuple(errors)


class IdentityActionRequest(
    IdentityRequest[IdentityT, NormalizedT],
    Generic[IdentityT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()


class ProtectedMutationRequest(
    IdentityActionRequest[IdentityT, NormalizedT],
    Generic[IdentityT, NormalizedT],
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


class ProtectedIdentityPathRequest(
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


class ProtectedIdentityCollectionCreateRequest(
    IdentityCollectionCreateRequest[IdentityT, PayloadT, NormalizedT],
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


class ProtectedIdentityPathCreateRequest(
    IdentityPathCreateRequest[IdentityT, PathT, PayloadT, NormalizedT],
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


class ProtectedIdentityPathUpdateRequest(
    IdentityPathUpdateRequest[IdentityT, PathT, PayloadT, NormalizedT],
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


class IdentityPathActionRequest(
    IdentityPathRequest[IdentityT, PathT, PathT],
    Generic[IdentityT, PathT],
):
    operation_kind = RequestOperationKind.MUTATION

    def normalize(self) -> PathT:
        return self.route

    @property
    def service_input(self) -> PathT:
        return self.require_normalized()


class IdentityPathDeleteRequest(
    IdentityPathRequest[IdentityT, PathT, None],
    Generic[IdentityT, PathT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> PathT:
        return self.route


class ProtectedIdentityPathDeleteRequest(
    IdentityPathDeleteRequest[IdentityT, PathT],
    Generic[IdentityT, PathT],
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
    "GovernedIdentityPathRequest",
    "GovernedIdentityPathPayloadRequest",
    "GovernedIdentityQueryCollectionRequest",
    "GovernedIdentityPathQueryRequest",
    "GovernedIdentityRequest",
    "GovernedIdentityQueryRequest",
    "IdentityActionRequest",
    "IdentityCollectionCreateRequest",
    "IdentityPathActionRequest",
    "IdentityPathCreateRequest",
    "IdentityPathDeleteRequest",
    "IdentityPathUpdateRequest",
    "IdentityQueryCollectionRequest",
    "ProtectedIdentityCollectionCreateRequest",
    "ProtectedIdentityPathRequest",
    "ProtectedIdentityPathCreateRequest",
    "ProtectedIdentityPathDeleteRequest",
    "ProtectedIdentityPathUpdateRequest",
    "ProtectedMutationRequest",
]
