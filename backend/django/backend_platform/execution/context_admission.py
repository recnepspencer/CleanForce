"""Opaque admission for identity context entering the deployment channel."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict

from backend_platform.authorization import ExecutionContext


class CounterfeitExecutionContext(PermissionError):
    """Raised before fact loading when context lacks trusted-edge provenance."""


class AdmittedExecutionContext:
    """An immutable execution context issued by a trusted application edge."""

    __slots__ = ("_context", "_identity", "_seal")

    def __init__(self, seal: object, context: ExecutionContext) -> None:
        from backend_platform.execution._context_issuance import (
            execution_context_issuance_authority,
        )

        if not execution_context_issuance_authority.is_seal(seal):
            raise CounterfeitExecutionContext(
                "execution context must be issued by a trusted application edge"
            )
        object.__setattr__(self, "_context", context)
        object.__setattr__(self, "_identity", _context_identity(context))
        object.__setattr__(self, "_seal", seal)

    def __setattr__(self, name: str, value: object) -> None:
        del name, value
        raise AttributeError("admitted execution contexts are immutable")

    def require(self) -> ExecutionContext:
        from backend_platform.execution._context_issuance import (
            execution_context_issuance_authority,
        )

        if not execution_context_issuance_authority.is_seal(self._seal):
            raise CounterfeitExecutionContext("execution context admission seal changed")
        if self._identity != _context_identity(self._context):
            raise CounterfeitExecutionContext("execution context admission identity changed")
        return self._context


def require_admitted_execution_context(value: object) -> ExecutionContext:
    if not isinstance(value, AdmittedExecutionContext):
        raise CounterfeitExecutionContext(
            "deployment invocation rejects caller-constructed execution context"
        )
    return value.require()


def _context_identity(context: ExecutionContext) -> str:
    payload = json.dumps(asdict(context), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


__all__ = [
    "AdmittedExecutionContext",
    "CounterfeitExecutionContext",
    "require_admitted_execution_context",
]
