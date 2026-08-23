"""The application-neutral authorization vocabulary.

Applications extend this vocabulary by registering their own capability
definitions. The platform only provides the stable entry-point convention and
does not ship product-specific permissions.
"""

from __future__ import annotations

from backend_platform.authorization.runtime.contracts import AuthorizationCapabilityDefinition

AUTHORIZATION_CAPABILITY_DEFINITIONS: tuple[AuthorizationCapabilityDefinition, ...] = ()


__all__ = [
    "AUTHORIZATION_CAPABILITY_DEFINITIONS",
]
