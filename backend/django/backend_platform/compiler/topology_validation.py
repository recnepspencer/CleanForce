from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable

from backend_platform.application.definitions import DomainDefinition
from backend_platform.diagnostics import CompilationDiagnostic


def claim_map(
    domains: tuple[DomainDefinition, ...],
    select: Callable[[DomainDefinition], list[str]],
) -> dict[str, tuple[str, ...]]:
    """Return every domain claiming each identity without choosing a winner."""

    claims: dict[str, set[str]] = {}
    for domain in domains:
        for identity in select(domain):
            claims.setdefault(identity, set()).add(domain.domain_id)
    return {identity: tuple(sorted(owners)) for identity, owners in claims.items()}


def merged_graph(
    edges: Iterable[tuple[str, tuple[str, ...]]],
) -> dict[str, tuple[str, ...]]:
    """Union every declaration's edges so graph results are order-independent."""

    merged: dict[str, set[str]] = {}
    for identity, targets in edges:
        merged.setdefault(identity, set()).update(targets)
    return {identity: tuple(sorted(targets)) for identity, targets in merged.items()}


def report_disputes(
    code: str,
    claims: dict[str, tuple[str, ...]],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    for identity, owners in sorted(claims.items()):
        if len(owners) > 1:
            diagnostics.append(diagnostic(code, identity, "owned by " + " and ".join(owners)))


def contract_name(contract: type[object]) -> str:
    """Use module-qualified names so same-named contracts remain distinct."""

    return f"{contract.__module__}.{contract.__qualname__}"


def repeated_contracts(contracts: list[type[object]]) -> list[type[object]]:
    """Return contracts bound more than once, comparing by identity."""

    counts = Counter(contracts)
    return [
        contract for contract in counts if counts[contract] > 1 for _ in range(counts[contract])
    ]


def require_unique(
    kind: str,
    identities: list[str],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    for identity, count in Counter(identities).items():
        if count > 1:
            diagnostics.append(diagnostic(f"{kind}.duplicate", identity, f"declared {count} times"))


def append_cycles(
    code: str,
    graph: dict[str, tuple[str, ...]],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    visited: set[str] = set()
    active: list[str] = []

    def visit(identity: str) -> None:
        if identity in active:
            cycle = active[active.index(identity) :] + [identity]
            diagnostics.append(diagnostic(code, identity, " -> ".join(cycle)))
            return
        if identity in visited:
            return
        active.append(identity)
        for dependency in graph.get(identity, ()):
            if dependency in graph:
                visit(dependency)
        active.pop()
        visited.add(identity)

    for identity in sorted(graph):
        visit(identity)


def diagnostic(code: str, location: str, message: str) -> CompilationDiagnostic:
    return CompilationDiagnostic(code=code, location=location, message=message)
