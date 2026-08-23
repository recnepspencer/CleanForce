"""Private construction authority for authorization proofs.

The seal lives here rather than in `proof` so that importing the proof type — to
annotate a handler, which every operation must do — does not hand the importer
the ability to mint one. The deployment channel is the production caller; the
explicit testing-infrastructure kernel is the only non-production caller.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

if TYPE_CHECKING:
    from backend_platform.authorization.decisions import AuthorizationDecision
    from backend_platform.authorization.plans import AuthorizationPlanDefinition
    from backend_platform.authorization.proof import AuthorizationProof

InputT = TypeVar("InputT")


class AuthorizationProofAuthority:
    """Seal-owning runtime authority; not part of the public authorization facade."""

    __slots__ = ("__seal",)

    def __init__(self) -> None:
        self.__seal = object()

    def is_seal(self, candidate: object) -> bool:
        return candidate is self.__seal

    def issue(
        self,
        operation_id: str,
        value: InputT,
        decision: AuthorizationDecision,
        plan: AuthorizationPlanDefinition,
    ) -> AuthorizationProof[InputT]:
        from backend_platform.authorization.proof import AuthorizationProof

        if decision.trace.policy_id != plan.policy_id:
            raise ValueError("authorization decision does not belong to the compiled policy")
        if decision.trace.capability_id != plan.capability_id:
            raise ValueError("authorization decision does not belong to the compiled capability")
        if decision.trace.posture is not plan.posture:
            raise ValueError("authorization decision does not belong to the compiled posture")
        return AuthorizationProof(self.__seal, operation_id, value, decision)


authorization_proof_authority = AuthorizationProofAuthority()


__all__: list[str] = []
