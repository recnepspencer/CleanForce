from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from django.http import HttpRequest

from backend_platform.authorization.runtime import read_recorded_boundary_decisions
from backend_platform.proof import ProofBoundControllerInput, ProofBoundIdentityContext

IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")


def build_identity_context(
    request: HttpRequest,
    resolver: Callable[[HttpRequest], IdentityT],
) -> ProofBoundIdentityContext[IdentityT]:
    return ProofBoundIdentityContext(
        identity=resolver(request),
        boundary_decisions=read_recorded_boundary_decisions(request),
    )


def build_path_context(
    request: HttpRequest,
    resolver: Callable[[HttpRequest], IdentityT],
    *,
    path: PathT,
) -> ProofBoundControllerInput[IdentityT, PathT]:
    return ProofBoundControllerInput(
        identity=resolver(request),
        payload=path,
        boundary_decisions=read_recorded_boundary_decisions(request),
    )


__all__ = ["build_identity_context", "build_path_context"]
