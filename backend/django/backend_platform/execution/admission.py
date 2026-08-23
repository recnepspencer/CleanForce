"""Opaque proof that one operation was admitted by one compiled deployment."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, is_dataclass

from backend_platform.authorization import (
    AuthorizationDecision,
    AuthorizationProof,
    ExecutionContext,
)
from backend_platform.compiler import CompiledOperation


class CounterfeitAdmittedInvocation(PermissionError):
    """The value was not issued by the compiled invocation authority."""


@dataclass(frozen=True, slots=True)
class InvocationMaterial:
    application_identity: str
    operation: CompiledOperation
    value: object
    context: ExecutionContext
    decision: AuthorizationDecision
    proof: AuthorizationProof[object]
    dependency_providers: tuple[object, ...]


class AdmittedInvocation:
    """An authorized, dependency-bound invocation unavailable to application code."""

    __slots__ = (
        "_application_identity",
        "_context",
        "_decision",
        "_dependency_providers",
        "_input_identity",
        "_operation",
        "_proof",
        "_seal",
        "_value",
    )

    def __init__(
        self,
        seal: object,
        material: InvocationMaterial,
    ) -> None:
        from backend_platform.execution._issuance import invocation_issuance_authority

        if not invocation_issuance_authority.is_seal(seal):
            raise CounterfeitAdmittedInvocation(
                "admitted invocations are issued only by the compiled invocation authority"
            )
        object.__setattr__(self, "_seal", seal)
        object.__setattr__(self, "_application_identity", material.application_identity)
        object.__setattr__(self, "_operation", material.operation)
        object.__setattr__(self, "_value", material.value)
        object.__setattr__(self, "_input_identity", input_identity(material.value))
        object.__setattr__(self, "_context", material.context)
        object.__setattr__(self, "_decision", material.decision)
        object.__setattr__(self, "_proof", material.proof)
        object.__setattr__(self, "_dependency_providers", material.dependency_providers)

    def __setattr__(self, name: str, value: object) -> None:
        del name, value
        raise AttributeError("admitted invocations are immutable")

    @property
    def material(self) -> InvocationMaterial:
        return InvocationMaterial(
            self._application_identity,
            self._operation,
            self._value,
            self._context,
            self._decision,
            self._proof,
            self._dependency_providers,
        )

    @property
    def admitted_input_identity(self) -> str:
        return self._input_identity

    def is_issued(self) -> bool:
        from backend_platform.execution._issuance import invocation_issuance_authority

        return invocation_issuance_authority.is_seal(self._seal)


def require_admitted_invocation(
    value: object,
    expected_application_identity: str,
) -> AdmittedInvocation:
    if not isinstance(value, AdmittedInvocation) or not value.is_issued():
        raise CounterfeitAdmittedInvocation("the executor requires an admitted invocation")
    material = value.material
    if material.application_identity != expected_application_identity:
        raise CounterfeitAdmittedInvocation(
            "the admitted invocation belongs to another compiled application"
        )
    if value.admitted_input_identity != input_identity(material.value):
        raise CounterfeitAdmittedInvocation("the admitted input changed after authorization")
    if material.proof.operation_id != material.operation.definition.operation_id:
        raise CounterfeitAdmittedInvocation("the authorization proof belongs to another operation")
    trace = material.decision.trace
    context = material.context
    if (
        trace.principal_id,
        trace.actor_id,
        trace.effective_subject_id,
    ) != (context.principal_id, context.actor_id, context.effective_subject_id):
        raise CounterfeitAdmittedInvocation("the admitted identity provenance changed")
    return value


def input_identity(value: object) -> str:
    payload = _json_value(value)
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _json_value(value: object) -> object:
    dumper = getattr(value, "model_dump", None)
    if callable(dumper):
        return {"type": _type_name(value), "value": dumper(mode="json")}
    if is_dataclass(value) and not isinstance(value, type):
        return {"type": _type_name(value), "value": asdict(value)}
    return {"type": _type_name(value), "value": repr(value)}


def _type_name(value: object) -> str:
    kind = type(value)
    return f"{kind.__module__}.{kind.__qualname__}"


__all__ = [
    "AdmittedInvocation",
    "CounterfeitAdmittedInvocation",
    "InvocationMaterial",
    "require_admitted_invocation",
]
