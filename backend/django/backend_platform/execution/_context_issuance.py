"""Private authority for execution contexts derived at trusted edges."""

from __future__ import annotations

from backend_platform.authorization import ExecutionContext
from backend_platform.execution.context_admission import AdmittedExecutionContext


class ExecutionContextIssuanceAuthority:
    __slots__ = ("__seal",)

    def __init__(self) -> None:
        self.__seal = object()

    def is_seal(self, candidate: object) -> bool:
        return candidate is self.__seal

    def issue(self, context: ExecutionContext) -> AdmittedExecutionContext:
        return AdmittedExecutionContext(self.__seal, context)


execution_context_issuance_authority = ExecutionContextIssuanceAuthority()


__all__: tuple[str, ...] = ()
