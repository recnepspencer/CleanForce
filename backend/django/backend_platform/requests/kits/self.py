from __future__ import annotations

from typing import Generic, TypeVar

from backend_platform.requests.contracts import IdentityPayloadRequest, RequestOperationKind

IdentityT = TypeVar("IdentityT")
PayloadT = TypeVar("PayloadT")
NormalizedT = TypeVar("NormalizedT")


class SelfPathlessUpdateRequest(
    IdentityPayloadRequest[IdentityT, PayloadT, NormalizedT],
    Generic[IdentityT, PayloadT, NormalizedT],
):
    operation_kind = RequestOperationKind.MUTATION

    @property
    def service_input(self) -> NormalizedT:
        return self.require_normalized()

    def build_access_resource(self, *, resolved_models: dict[str, object]) -> object:
        return self.actor


class ProtectedSelfPathlessUpdateRequest(
    SelfPathlessUpdateRequest[IdentityT, PayloadT, NormalizedT],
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


__all__ = [
    "ProtectedSelfPathlessUpdateRequest",
    "SelfPathlessUpdateRequest",
]
