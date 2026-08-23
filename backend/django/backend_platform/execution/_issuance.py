"""Private issuance for proof-bearing operation invocations."""

from __future__ import annotations

from backend_platform.execution.admission import AdmittedInvocation, InvocationMaterial


class InvocationIssuanceAuthority:
    """Seal-owning runtime authority for already-admitted invocation values."""

    __slots__ = ("__seal",)

    def __init__(self) -> None:
        self.__seal = object()

    def is_seal(self, candidate: object) -> bool:
        return candidate is self.__seal

    def issue(self, material: InvocationMaterial) -> AdmittedInvocation:
        return AdmittedInvocation(self.__seal, material)


invocation_issuance_authority = InvocationIssuanceAuthority()


__all__: tuple[str, ...] = ()
