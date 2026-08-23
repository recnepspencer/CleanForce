from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from backend_platform.authorization.runtime.contracts import AuthorizationDecision

IdentityT = TypeVar("IdentityT")
PayloadT = TypeVar("PayloadT")


@dataclass(frozen=True)
class ProofBoundIdentityContext(Generic[IdentityT]):
    identity: IdentityT
    boundary_decisions: tuple[AuthorizationDecision, ...] = ()


@dataclass(frozen=True)
class ProofBoundControllerInput(Generic[IdentityT, PayloadT]):
    identity: IdentityT
    payload: PayloadT
    boundary_decisions: tuple[AuthorizationDecision, ...] = ()
