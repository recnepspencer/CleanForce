"""The handle a handler is given, which only an allowed execution can produce.

The earlier handler-input type was an ordinary frozen dataclass carrying a free
`authorization_id: str`. Anybody could build one, which meant "handlers cannot
run until the executor has produced an allowed authorization proof" was a
property of how the executor happened to be written rather than a property of
the type. A test that called a handler directly got the same mutation ports a
compiled, authorized execution would.

This is the same issuance pattern the HTTP compiler already uses for
`CompiledHttpApi`: construction requires a seal held in a private module, so the
only way to obtain one is to have been allowed. The proof carries the decision
that allowed it, which is what makes "which policy admitted this write" an
answerable question at the point of the write rather than only in a log.

Denial has no representation here on purpose. There is no `AuthorizationProof`
for a denied decision, so the executor cannot bind a mutation port for one — the
absence of the type is the enforcement, not a flag somebody has to check.
"""

from __future__ import annotations

from typing import Generic, TypeVar

from backend_platform.authorization._issuance import authorization_proof_authority
from backend_platform.authorization.decisions import AuthorizationDecision

InputT = TypeVar("InputT")


class CounterfeitAuthorizationProof(PermissionError):
    pass


class AuthorizationProof(Generic[InputT]):
    """A validated input plus the allowed decision that admitted it."""

    __slots__ = ("_decision", "_operation_id", "_value")
    _decision: AuthorizationDecision
    _operation_id: str
    _value: InputT

    def __init__(
        self,
        seal: object,
        operation_id: str,
        value: InputT,
        decision: AuthorizationDecision,
    ) -> None:
        if not authorization_proof_authority.is_seal(seal):
            raise CounterfeitAuthorizationProof(
                "authorization proofs are issued only by an admitted invocation"
            )
        if not decision.allowed:
            raise CounterfeitAuthorizationProof(
                "an authorization proof cannot carry a decision that was not an allowance"
            )
        if not operation_id.strip():
            raise CounterfeitAuthorizationProof(
                "authorization proofs require an operation identity"
            )
        object.__setattr__(self, "_operation_id", operation_id)
        object.__setattr__(self, "_value", value)
        object.__setattr__(self, "_decision", decision)

    def __setattr__(self, name: str, value: object) -> None:
        del name, value
        raise AttributeError("authorization proofs are immutable")

    @property
    def value(self) -> InputT:
        return self._value

    @property
    def decision(self) -> AuthorizationDecision:
        return self._decision

    @property
    def operation_id(self) -> str:
        return self._operation_id

    @property
    def authorization_id(self) -> str:
        return self._decision.trace.policy_id


__all__ = ["AuthorizationProof", "CounterfeitAuthorizationProof"]
