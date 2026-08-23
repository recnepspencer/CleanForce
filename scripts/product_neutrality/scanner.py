"""Structural scanners shared by repository and wheel neutrality checks."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable
from pathlib import Path

from .ast_analysis import scan_python_source
from .contracts import NeutralityDiagnostic, NeutralityResult
from .policy import NeutralityPolicy, load_policy

RUNTIME_ROOTS = frozenset({"backend_platform", "cleanforce_identity"})
DEFAULT_PATH_SEGMENTS = frozenset({"aust", "mrs", "pm", "product", "qms", "workplace"})
DEFAULT_PUBLIC_TERMS = frozenset({"aust", "mrs", "pm", "qms", "workplace"})
_PATH_PART = re.compile(r"[A-Za-z0-9]+")


def scan_repository(repository_root: Path) -> NeutralityResult:
    """Scan the repository-owned runtime and public scope."""

    policy, policy_diagnostics = load_policy(repository_root)
    scopes = {
        "runtime_roots": [
            path
            for path in (policy.governed_paths if policy else ())
            if path in RUNTIME_ROOTS or path.endswith(tuple(f"/{root}" for root in RUNTIME_ROOTS))
        ],
        "public_documents": list(policy.public_documents) if policy else [],
    }
    if policy is None:
        return NeutralityResult(False, tuple(policy_diagnostics), scopes)

    diagnostics = list(policy_diagnostics)
    public_documents = set(policy.public_documents)
    seen_files: set[str] = set()
    for governed in policy.governed_paths:
        path = repository_root / governed
        for candidate in _scope_candidates(path):
            relative = candidate.relative_to(repository_root).as_posix()
            if candidate.is_file() and relative in seen_files:
                continue
            if candidate.is_file():
                seen_files.add(relative)
            diagnostics.extend(_path_diagnostics(relative, policy.forbidden_path_segments))
            if not candidate.is_file():
                continue
            if candidate.suffix.lower() == ".py":
                diagnostics.extend(
                    scan_python_source(
                        relative,
                        candidate.read_bytes(),
                        policy.forbidden_path_segments,
                        policy.forbidden_public_terms,
                    )
                )
            elif _is_runtime_scope(relative):
                diagnostics.extend(
                    _runtime_resource_diagnostics(
                        relative,
                        candidate,
                        policy.forbidden_public_terms,
                    )
                )
            if relative in public_documents:
                diagnostics.extend(
                    _text_file_diagnostics(
                        relative,
                        candidate,
                        policy.forbidden_public_terms,
                        code="product-neutrality.forbidden-public-identifier",
                    )
                )
            if relative == "pyproject.toml":
                diagnostics.extend(_metadata_file_diagnostics(candidate, policy))
    return NeutralityResult(not diagnostics, tuple(diagnostics), scopes)


def scan_wheel(
    members: Iterable[str],
    python_sources: dict[str, bytes],
    metadata_texts: dict[str, str],
    resource_texts: dict[str, str] | None = None,
) -> list[NeutralityDiagnostic]:
    """Apply the same segment, AST, and public-term rules to wheel contents."""

    diagnostics: list[NeutralityDiagnostic] = []
    for member in tuple(members):
        diagnostics.extend(_path_diagnostics(member, DEFAULT_PATH_SEGMENTS))
    for member, source in python_sources.items():
        diagnostics.extend(
            scan_python_source(member, source, DEFAULT_PATH_SEGMENTS, DEFAULT_PUBLIC_TERMS)
        )
    for label, value in (resource_texts or {}).items():
        diagnostics.extend(
            _public_text_diagnostics(
                label,
                value,
                DEFAULT_PUBLIC_TERMS,
                code="product-neutrality.forbidden-runtime-resource",
            )
        )
    for label, value in metadata_texts.items():
        diagnostics.extend(
            _public_text_diagnostics(
                label,
                value,
                DEFAULT_PUBLIC_TERMS,
                code="product-neutrality.forbidden-metadata",
            )
        )
    return diagnostics


def _scope_candidates(path: Path) -> tuple[Path, ...]:
    if path.is_file():
        return (path,)
    return (path, *sorted(path.rglob("*")))


def _path_diagnostics(
    relative_path: str,
    forbidden_path_segments: Iterable[str],
) -> list[NeutralityDiagnostic]:
    forbidden = frozenset(forbidden_path_segments)
    component = next(
        (part for part in _path_components(relative_path) if part in forbidden),
        None,
    )
    if component is None:
        return []
    return [
        NeutralityDiagnostic(
            "product-neutrality.forbidden-path",
            relative_path,
            f"path contains forbidden component {component!r}",
        )
    ]


def _text_file_diagnostics(
    relative_path: str,
    path: Path,
    forbidden_terms: Iterable[str],
    *,
    code: str,
) -> list[NeutralityDiagnostic]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [
            NeutralityDiagnostic(
                "product-neutrality.provenance-scope-invalid",
                relative_path,
                f"cannot read governed text: {exc}",
            )
        ]
    return _public_text_diagnostics(relative_path, text, forbidden_terms, code=code)


def _runtime_resource_diagnostics(
    relative_path: str,
    path: Path,
    forbidden_terms: Iterable[str],
) -> list[NeutralityDiagnostic]:
    try:
        content = path.read_bytes()
    except OSError as exc:
        return [
            NeutralityDiagnostic(
                "product-neutrality.provenance-scope-invalid",
                relative_path,
                f"cannot read governed resource: {exc}",
            )
        ]
    if b"\0" in content:
        return []
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return []
    return _public_text_diagnostics(
        relative_path,
        text,
        forbidden_terms,
        code="product-neutrality.forbidden-runtime-resource",
    )


def _metadata_file_diagnostics(path: Path, policy: NeutralityPolicy) -> list[NeutralityDiagnostic]:
    try:
        value = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        return [
            NeutralityDiagnostic(
                "product-neutrality.provenance-scope-invalid",
                "pyproject.toml",
                f"cannot parse metadata: {exc}",
            )
        ]
    diagnostics: list[NeutralityDiagnostic] = []
    for key, text in _string_values(value):
        diagnostics.extend(
            _public_text_diagnostics(
                f"pyproject.toml:{key}",
                text,
                policy.forbidden_public_terms,
                code="product-neutrality.forbidden-metadata",
            )
        )
    return diagnostics


def _public_text_diagnostics(
    relative_path: str,
    text: str,
    forbidden_terms: Iterable[str],
    *,
    code: str,
) -> list[NeutralityDiagnostic]:
    diagnostics: list[NeutralityDiagnostic] = []
    lines = text.splitlines()
    for term in sorted(set(forbidden_terms)):
        pattern = re.compile(
            rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])",
            re.IGNORECASE,
        )
        for line_number, line in enumerate(lines, 1):
            if pattern.search(line):
                diagnostics.append(
                    NeutralityDiagnostic(
                        code,
                        relative_path,
                        f"public text contains forbidden term {term!r}",
                        line_number,
                    )
                )
    return diagnostics


def _string_values(value: object, prefix: str = "") -> Iterable[tuple[str, str]]:
    if isinstance(value, dict):
        for key, child in value.items():
            child_prefix = f"{prefix}.{key}" if prefix else str(key)
            yield from _string_values(child, child_prefix)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _string_values(child, f"{prefix}[{index}]")
    elif isinstance(value, str):
        yield prefix, value


def _path_components(value: str) -> tuple[str, ...]:
    return tuple(part.lower() for part in _PATH_PART.findall(value.replace("\\", "/")))


def _is_runtime_scope(relative: str) -> bool:
    return relative.startswith(
        (
            "backend/django/backend_platform/",
            "backend/django/cleanforce_identity/",
            "examples/django_consumer/",
        )
    )
