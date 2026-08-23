"""Product-neutrality scope owned directly by the CleanForce repository."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contracts import NeutralityDiagnostic

GOVERNED_PATHS = (
    "backend/django/backend_platform",
    "backend/django/cleanforce_identity",
    "examples/django_consumer",
    "pyproject.toml",
    "README.md",
    "docs/architecture/backend-platform.md",
    "docs/authentication.md",
    "docs/extension-points.md",
    "docs/installation.md",
    "docs/contributor-workflow.md",
    "docs/coding-guidelines/composition-laws.md",
    "docs/coding-guidelines/domain-structure-laws.md",
    "docs/coding-guidelines/architecture-enforcement.md",
)
PUBLIC_DOCUMENTS = tuple(path for path in GOVERNED_PATHS if path.endswith(".md"))
FORBIDDEN_PATH_SEGMENTS = frozenset({"aust", "mrs", "pm", "product", "qms", "workplace"})
FORBIDDEN_PUBLIC_TERMS = frozenset({"aust", "mrs", "pm", "qms", "workplace"})


@dataclass(frozen=True)
class NeutralityPolicy:
    governed_paths: tuple[str, ...]
    public_documents: tuple[str, ...]
    forbidden_path_segments: frozenset[str]
    forbidden_public_terms: frozenset[str]


def load_policy(
    repository_root: Path,
) -> tuple[NeutralityPolicy | None, list[NeutralityDiagnostic]]:
    missing = tuple(path for path in GOVERNED_PATHS if not (repository_root / path).exists())
    if missing:
        return None, [
            NeutralityDiagnostic(
                "product-neutrality.governed-root-missing",
                path,
                "required governed path does not exist",
            )
            for path in missing
        ]
    return (
        NeutralityPolicy(
            GOVERNED_PATHS,
            PUBLIC_DOCUMENTS,
            FORBIDDEN_PATH_SEGMENTS,
            FORBIDDEN_PUBLIC_TERMS,
        ),
        [],
    )
