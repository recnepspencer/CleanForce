from __future__ import annotations

from typing import cast

_DOMAINS: dict[str, DomainIdentity] = {}
_OPERATIONS: dict[str, OperationIdentity] = {}
_PROBLEMS: dict[str, ProblemIdentity] = {}
_OPERATION_OWNERS: dict[int, DomainIdentity] = {}
_PROBLEM_OWNERS: dict[int, DomainIdentity] = {}


class DomainIdentity(str):
    """The interned, immutable identity authority for one compiled domain."""

    __slots__ = ()

    def __new__(cls, value: str) -> DomainIdentity:
        normalized = _validated_identity(value, "domain")
        existing = _DOMAINS.get(normalized)
        if existing is not None:
            return existing
        identity = cast(DomainIdentity, str.__new__(cls, normalized))
        _DOMAINS[normalized] = identity
        return identity

    def operation(self, suffix: str) -> OperationIdentity:
        return OperationIdentity(self, suffix)

    def problem(self, suffix: str) -> ProblemIdentity:
        return ProblemIdentity(self, suffix)


class OperationIdentity(str):
    """An immutable operation identity derived from one canonical domain."""

    __slots__ = ()

    def __new__(
        cls,
        domain: DomainIdentity,
        suffix: str,
    ) -> OperationIdentity:
        if not isinstance(domain, DomainIdentity):
            raise TypeError("operation identities require a DomainIdentity owner")
        local_suffix = _validated_suffix(suffix, "operation")
        serialized = f"{domain}.{local_suffix}"
        existing = _OPERATIONS.get(serialized)
        if existing is not None:
            if existing.domain is not domain:
                raise ValueError("operation identity owner conflicts with its authority")
            return existing
        identity = cast(OperationIdentity, str.__new__(cls, serialized))
        _OPERATIONS[serialized] = identity
        _OPERATION_OWNERS[id(identity)] = domain
        return identity

    @property
    def domain(self) -> DomainIdentity:
        return _issued_owner(self, _OPERATION_OWNERS, "operation")

    @property
    def suffix(self) -> str:
        owner = self.domain
        return self[len(owner) + 1 :]

    def __getnewargs__(self) -> tuple[DomainIdentity, str]:
        return self.domain, self.suffix


class ProblemIdentity(str):
    """An immutable problem identity derived from one canonical domain."""

    __slots__ = ()

    def __new__(
        cls,
        domain: DomainIdentity,
        suffix: str,
    ) -> ProblemIdentity:
        if not isinstance(domain, DomainIdentity):
            raise TypeError("problem identities require a DomainIdentity owner")
        local_suffix = _validated_suffix(suffix, "problem")
        serialized = f"{domain}.{local_suffix}"
        existing = _PROBLEMS.get(serialized)
        if existing is not None:
            if existing.domain is not domain:
                raise ValueError("problem identity owner conflicts with its authority")
            return existing
        identity = cast(ProblemIdentity, str.__new__(cls, serialized))
        _PROBLEMS[serialized] = identity
        _PROBLEM_OWNERS[id(identity)] = domain
        return identity

    @property
    def domain(self) -> DomainIdentity:
        return _issued_owner(self, _PROBLEM_OWNERS, "problem")

    @property
    def suffix(self) -> str:
        owner = self.domain
        return self[len(owner) + 1 :]

    def __getnewargs__(self) -> tuple[DomainIdentity, str]:
        return self.domain, self.suffix


def _issued_owner(
    value: str,
    owners: dict[int, DomainIdentity],
    kind: str,
) -> DomainIdentity:
    owner = owners.get(id(value))
    if owner is None:
        raise ValueError(f"{kind} identity was not issued by its domain authority")
    return owner


def _validated_identity(value: str, kind: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{kind} identity must be a string")
    if value != value.strip() or not value or ".." in value:
        raise ValueError(f"{kind} identity must be a non-empty dotted identity")
    if any(not part for part in value.split(".")):
        raise ValueError(f"{kind} identity contains an empty segment")
    return value


def _validated_suffix(value: str, kind: str) -> str:
    suffix = _validated_identity(value, f"{kind} suffix")
    if suffix.startswith(".") or suffix.endswith("."):
        raise ValueError(f"{kind} suffix must not start or end with a dot")
    return suffix


__all__ = ["DomainIdentity", "OperationIdentity", "ProblemIdentity"]
