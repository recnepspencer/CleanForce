"""Direct structural inspection for the CleanForce source distribution."""

from __future__ import annotations

import tarfile
from pathlib import Path, PurePosixPath

try:
    from scripts.product_neutrality.scanner import scan_wheel
except ModuleNotFoundError as exc:
    if exc.name != "scripts":
        raise
    from product_neutrality.scanner import scan_wheel

EXPECTED_ROOT = "cleanforce_backend_platform-0.1.0"
ALLOWED_ROOT_MEMBERS = frozenset(
    {"PKG-INFO", "README.md", "backend", "pyproject.toml", "setup.cfg"}
)
ALLOWED_BACKEND_ROOTS = frozenset(
    {"backend_platform", "cleanforce_backend_platform.egg-info", "cleanforce_identity"}
)
FORBIDDEN_PARTS = frozenset(
    {".git", ".mypy_cache", ".pytest_cache", ".ruff_cache", "__pycache__", "build", "dist"}
)
FORBIDDEN_SUFFIXES = (".pyc", ".pyo", ".sqlite3")


def sdist_failures(distribution: Path) -> list[str]:
    if not distribution.is_file():
        return [f"distribution-integrity: missing source distribution {distribution}"]
    try:
        with tarfile.open(distribution, mode="r:gz") as archive:
            members = archive.getmembers()
            failures = _member_failures(members)
            if failures:
                return failures
            python_sources, metadata_texts = _read_text_members(archive, members)
    except (OSError, tarfile.TarError) as exc:
        return [f"distribution-integrity: cannot read source distribution: {exc}"]

    diagnostics = scan_wheel(
        (member.name for member in members),
        python_sources,
        metadata_texts,
    )
    return [
        f"{diagnostic.code}: {diagnostic.path}: {diagnostic.message}" for diagnostic in diagnostics
    ]


def _member_failures(members: list[tarfile.TarInfo]) -> list[str]:
    failures: list[str] = []
    files = [member for member in members if member.isfile()]
    for member in members:
        path = PurePosixPath(member.name)
        parts = path.parts
        if not parts or parts[0] != EXPECTED_ROOT or ".." in parts or path.is_absolute():
            failures.append(f"distribution-integrity: unsafe sdist member {member.name}")
            continue
        if not (member.isfile() or member.isdir()):
            failures.append(f"distribution-integrity: linked or special sdist member {member.name}")
        if any(part in FORBIDDEN_PARTS for part in parts) or member.name.endswith(
            FORBIDDEN_SUFFIXES
        ):
            failures.append(f"distribution-integrity: generated residue in sdist: {member.name}")
        if len(parts) >= 2 and parts[1] not in ALLOWED_ROOT_MEMBERS:
            failures.append(f"distribution-integrity: unexpected sdist root member {member.name}")
        if (
            len(parts) >= 4
            and parts[1:3] == ("backend", "django")
            and parts[3] not in ALLOWED_BACKEND_ROOTS
        ):
            failures.append(f"distribution-integrity: unexpected backend package {member.name}")
    required = {
        f"{EXPECTED_ROOT}/PKG-INFO",
        f"{EXPECTED_ROOT}/README.md",
        f"{EXPECTED_ROOT}/pyproject.toml",
        f"{EXPECTED_ROOT}/backend/django/backend_platform/__init__.py",
        f"{EXPECTED_ROOT}/backend/django/cleanforce_identity/__init__.py",
    }
    missing = sorted(required - {member.name for member in files})
    if missing:
        failures.append(f"distribution-integrity: missing sdist files: {', '.join(missing)}")
    return failures


def _read_text_members(
    archive: tarfile.TarFile,
    members: list[tarfile.TarInfo],
) -> tuple[dict[str, bytes], dict[str, str]]:
    python_sources: dict[str, bytes] = {}
    metadata_texts: dict[str, str] = {}
    for member in members:
        if not member.isfile():
            continue
        extracted = archive.extractfile(member)
        if extracted is None:
            continue
        content = extracted.read()
        label = member.name.removeprefix(f"{EXPECTED_ROOT}/")
        if member.name.endswith(".py"):
            python_sources[label] = content
        if label in {"PKG-INFO", "README.md", "pyproject.toml"}:
            metadata_texts[label] = content.decode("utf-8")
    return python_sources, metadata_texts


__all__ = ["sdist_failures"]
