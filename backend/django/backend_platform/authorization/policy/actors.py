from __future__ import annotations

from enum import StrEnum

from pydantic import field_validator

from backend_platform.contracts import ProjectionContract


class AccessActingMode(StrEnum):
    SELF = "self"
    IMPERSONATION = "impersonation"
    DELEGATION = "delegation"
    SYSTEM = "system"


class AccessActorContext(ProjectionContract):
    principal_id: str
    actor_id: str
    effective_subject_id: str
    authority_identity_id: str
    authority_scope_id: str
    proof_keys: tuple[str, ...] = ()
    acting_mode: AccessActingMode | str = AccessActingMode.SELF
    is_impersonating: bool = False
    auth_strength: str | None = None
    purpose_of_use: str | None = None
    delegation_chain: tuple[str, ...] = ()
    impersonation_chain: tuple[str, ...] = ()

    @field_validator("acting_mode", mode="before")
    @classmethod
    def _coerce_acting_mode(cls, value: object) -> object:
        if isinstance(value, AccessActingMode):
            return value
        if hasattr(value, "value"):
            return value.value
        return value

    @field_validator("proof_keys", mode="before")
    @classmethod
    def _normalize_proof_keys(cls, value: object) -> object:
        if value is None:
            return ()
        if isinstance(value, tuple):
            proof_keys = value
        elif isinstance(value, list):
            proof_keys = tuple(value)
        else:
            return value
        return normalize_access_proof_keys(tuple(str(key) for key in proof_keys))

    def has_proof(self, key: str) -> bool:
        return key in normalize_access_proof_keys(self.proof_keys)


def normalize_access_proof_keys(proof_keys: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(sorted(set(proof_keys)))


__all__ = [
    "AccessActorContext",
    "AccessActingMode",
    "normalize_access_proof_keys",
]
