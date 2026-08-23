from __future__ import annotations

from django.http import HttpRequest

from backend_platform.authorization.runtime.boundaries import (
    AuthorizationBoundaryArtifact,
    read_recorded_boundary_decisions,
    require_authenticated_boundary,
)
from backend_platform.authorization.runtime.identity import PlatformIdentityContext


def require_authenticated_identity(request: HttpRequest) -> PlatformIdentityContext:
    return require_authenticated_boundary(request).identity


__all__ = [
    "AuthorizationBoundaryArtifact",
    "read_recorded_boundary_decisions",
    "require_authenticated_boundary",
    "require_authenticated_identity",
]
