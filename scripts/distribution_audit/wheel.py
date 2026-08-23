"""Static inspection for the installable CleanForce wheel."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import re
import zipfile
from email.parser import Parser
from pathlib import Path

try:
    from scripts.distribution_audit.resources import read_runtime_text_resources
    from scripts.product_neutrality.scanner import scan_wheel
except ModuleNotFoundError as exc:
    if exc.name != "scripts":
        raise
    from product_neutrality.scanner import scan_wheel

    from distribution_audit.resources import read_runtime_text_resources

REQUIRED_ROOTS = frozenset({"backend_platform", "cleanforce_identity"})
EXPECTED_METADATA_ROOT = "cleanforce_backend_platform-0.1.0.dist-info"
ALLOWED_METADATA_FILES = frozenset(
    {"METADATA", "WHEEL", "RECORD", "entry_points.txt", "top_level.txt"}
)
REQUIRED_METADATA_FILES = frozenset({"METADATA", "WHEEL", "RECORD"})
REQUIRED_RUNTIME_FILES = frozenset(
    {
        "backend_platform/__init__.py",
        "backend_platform/migrations/__init__.py",
        "backend_platform/migrations/0001_initial.py",
        "cleanforce_identity/__init__.py",
        "cleanforce_identity/migrations/__init__.py",
        "cleanforce_identity/migrations/0001_initial.py",
        "cleanforce_identity/migrations/0002_reauth_consumption.py",
    }
)
FORBIDDEN_ROOTS = frozenset(
    {
        ".git",
        ".venv",
        "apps",
        "backend",
        "build",
        "config",
        "dist",
        "examples",
        "foundations",
        "scripts",
        "tests",
        "venv",
    }
)
REQUIRED_PYTHON = ">=3.13,<3.14"
EXPECTED_DISTRIBUTION_NAME = "cleanforce-backend-platform"
EXPECTED_DISTRIBUTION_VERSION = "0.1.0"
REQUIRED_RUNTIME_DEPENDENCY_NAMES = frozenset(
    {
        "django",
        "django-ninja",
        "openapi-spec-validator",
        "pillow",
        "pydantic",
        "requests",
        "watchfiles",
    }
)
OPTIONAL_DEPENDENCY_NAMES = frozenset({"psycopg", "python3-saml"})
REQUIRED_EXTRAS = frozenset({"saml"})
_REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def distribution_failures(
    distribution: Path,
    *,
    repository_root: Path | None = None,
) -> list[str]:
    """Return stable diagnostics for content or metadata outside the wheel contract."""

    if not distribution.is_file():
        return [f"distribution-integrity: missing artifact {distribution}"]
    if distribution.suffix != ".whl":
        return ["distribution-integrity: only wheel inspection is supported in this phase"]

    python_sources: dict[str, bytes] = {}
    metadata_texts: dict[str, str] = {}
    resource_texts: dict[str, str] = {}
    try:
        with zipfile.ZipFile(distribution) as archive:
            members = tuple(name for name in archive.namelist() if not name.endswith("/"))
            metadata = _read_metadata(archive, members)
            metadata_content_failures = _metadata_content_failures(archive, members)
            python_sources = {
                name: archive.read(name)
                for name in members
                if name.split("/", 1)[0] in REQUIRED_ROOTS and name.endswith(".py")
            }
            metadata_texts = {
                name: archive.read(name).decode("utf-8", errors="replace")
                for name in members
                if ".dist-info/" in name
                and name.rsplit("/", 1)[-1]
                in {"METADATA", "WHEEL", "entry_points.txt", "top_level.txt"}
            }
            resource_texts = read_runtime_text_resources(archive, members, REQUIRED_ROOTS)
    except (OSError, zipfile.BadZipFile) as exc:
        return [f"distribution-integrity: unreadable wheel: {exc}"]

    member_set = set(members)
    roots = {name.split("/", 1)[0] for name in members if "/" in name}
    metadata_roots = {root for root in roots if root.endswith(".dist-info")}
    failures: list[str] = []

    invalid_paths = sorted(name for name in members if _has_invalid_archive_path(name))
    if invalid_paths:
        failures.append("distribution-integrity: invalid archive paths are packaged")

    missing_roots = sorted(REQUIRED_ROOTS - roots)
    if missing_roots:
        failures.append(
            "distribution-integrity: missing package roots: " + ", ".join(missing_roots)
        )

    missing_runtime_files = sorted(REQUIRED_RUNTIME_FILES - member_set)
    if missing_runtime_files:
        failures.append(
            "distribution-integrity: missing runtime files: " + ", ".join(missing_runtime_files)
        )

    unexpected_roots = sorted(roots - REQUIRED_ROOTS - metadata_roots)
    if unexpected_roots:
        failures.append(
            "distribution-integrity: unexpected package roots present: "
            + ", ".join(unexpected_roots)
        )
    if metadata_roots != {EXPECTED_METADATA_ROOT}:
        failures.append(
            "distribution-integrity: unexpected metadata roots present: "
            + ", ".join(sorted(metadata_roots))
        )
    top_level_members = sorted(name for name in members if "/" not in name)
    if top_level_members:
        failures.append(
            "distribution-integrity: unexpected top-level wheel members: "
            + ", ".join(top_level_members)
        )

    forbidden = sorted(FORBIDDEN_ROOTS & roots)
    if forbidden:
        failures.append(
            "distribution-integrity: forbidden package roots present: " + ", ".join(forbidden)
        )

    if any("__pycache__/" in name or name.endswith((".pyc", ".pyo")) for name in members):
        failures.append("distribution-integrity: bytecode or cache files are packaged")
    if any(".egg-info/" in name.lower() for name in members):
        failures.append("distribution-integrity: editable metadata is packaged")
    if any(name.lower().endswith((".sqlite3", ".sqlite3-wal", ".sqlite3-shm")) for name in members):
        failures.append("distribution-integrity: local database files are packaged")

    runtime_members = sorted(name for name in members if name.split("/", 1)[0] in REQUIRED_ROOTS)
    failures.extend(
        _format_neutrality_failure(diagnostic)
        for diagnostic in scan_wheel(members, python_sources, metadata_texts, resource_texts)
    )
    if repository_root is not None:
        failures.extend(_runtime_inventory_failures(repository_root, runtime_members))

    failures.extend(_metadata_failures(metadata))
    failures.extend(metadata_content_failures)
    return failures


def _runtime_inventory_failures(repository_root: Path, members: list[str]) -> list[str]:
    expected = {
        f"{package}/{path.relative_to(package_root).as_posix()}"
        for package, relative_root in (
            ("backend_platform", "backend/django/backend_platform"),
            ("cleanforce_identity", "backend/django/cleanforce_identity"),
        )
        for package_root in [repository_root / relative_root]
        for path in package_root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix.lower() not in {".pyc", ".pyo"}
    }
    actual = set(members)
    failures: list[str] = []
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    if missing:
        failures.append(
            "distribution-integrity: runtime source files missing from wheel: " + ", ".join(missing)
        )
    if unexpected:
        failures.append(
            "distribution-integrity: unexpected runtime files in wheel: " + ", ".join(unexpected)
        )
    return failures


def _format_neutrality_failure(diagnostic) -> str:
    detail = f"{diagnostic.path}: {diagnostic.message}"
    if diagnostic.line is not None:
        detail = f"{diagnostic.path}:{diagnostic.line}: {diagnostic.message}"
    if diagnostic.code == "product-neutrality.forbidden-path":
        return f"distribution-integrity: {diagnostic.code}: forbidden product residue: {detail}"
    return f"distribution-integrity: {diagnostic.code}: {detail}"


def _read_metadata(archive: zipfile.ZipFile, members: tuple[str, ...]):
    metadata_paths = sorted(name for name in members if name.endswith(".dist-info/METADATA"))
    if len(metadata_paths) != 1:
        return None
    try:
        return Parser().parsestr(archive.read(metadata_paths[0]).decode("utf-8"))
    except (UnicodeDecodeError, KeyError):
        return None


def _metadata_failures(metadata) -> list[str]:
    if metadata is None:
        return ["distribution-integrity: missing or unreadable wheel metadata"]

    failures: list[str] = []
    actual_name = _normalize_distribution_name(metadata.get("Name") or "")
    expected_name = _normalize_distribution_name(EXPECTED_DISTRIBUTION_NAME)
    if actual_name != expected_name:
        failures.append(
            "distribution-integrity: unexpected distribution name metadata; "
            f"expected {EXPECTED_DISTRIBUTION_NAME!r}"
        )
    if (metadata.get("Version") or "").strip() != EXPECTED_DISTRIBUTION_VERSION:
        failures.append(
            "distribution-integrity: unexpected distribution version metadata; "
            f"expected {EXPECTED_DISTRIBUTION_VERSION!r}"
        )

    actual_python = {
        part.strip() for part in (metadata.get("Requires-Python") or "").split(",") if part.strip()
    }
    expected_python = {part.strip() for part in REQUIRED_PYTHON.split(",")}
    if actual_python != expected_python:
        failures.append(
            "distribution-integrity: unsupported Requires-Python metadata; "
            f"expected {REQUIRED_PYTHON!r}"
        )

    requirements = tuple(metadata.get_all("Requires-Dist", ()))
    base_dependency_names: set[str] = set()
    for requirement in requirements:
        name = _requirement_name(requirement)
        if name is None:
            failures.append(
                "distribution-integrity: unreadable declared runtime dependency metadata"
            )
            continue
        if not _has_extra_marker(requirement):
            base_dependency_names.add(name)

    missing_dependencies = sorted(REQUIRED_RUNTIME_DEPENDENCY_NAMES - base_dependency_names)
    for dependency in missing_dependencies:
        failures.append(
            f"distribution-integrity: missing declared runtime dependency: {dependency}"
        )

    unconditional_optional = sorted(OPTIONAL_DEPENDENCY_NAMES & base_dependency_names)
    if unconditional_optional:
        failures.append(
            "distribution-integrity: optional dependencies declared unconditionally: "
            + ", ".join(unconditional_optional)
        )

    extras = {
        str(extra).strip().lower()
        for extra in metadata.get_all("Provides-Extra", ())
        if str(extra).strip()
    }
    missing_extras = sorted(REQUIRED_EXTRAS - extras)
    if missing_extras:
        failures.append(
            "distribution-integrity: missing declared optional extras: " + ", ".join(missing_extras)
        )
    return failures


def _metadata_content_failures(
    archive: zipfile.ZipFile,
    members: tuple[str, ...],
) -> list[str]:
    metadata_members = sorted(
        name for name in members if name.startswith(f"{EXPECTED_METADATA_ROOT}/")
    )
    failures: list[str] = []
    unexpected = sorted(
        name.removeprefix(f"{EXPECTED_METADATA_ROOT}/")
        for name in metadata_members
        if name.removeprefix(f"{EXPECTED_METADATA_ROOT}/") not in ALLOWED_METADATA_FILES
    )
    if unexpected:
        failures.append(
            "distribution-integrity: unexpected metadata files present: " + ", ".join(unexpected)
        )

    metadata_names = {name.removeprefix(f"{EXPECTED_METADATA_ROOT}/") for name in metadata_members}
    missing = sorted(REQUIRED_METADATA_FILES - metadata_names)
    if missing:
        failures.append(
            "distribution-integrity: required metadata files are missing: " + ", ".join(missing)
        )

    wheel_name = f"{EXPECTED_METADATA_ROOT}/WHEEL"
    if wheel_name in members:
        try:
            wheel_metadata = Parser().parsestr(archive.read(wheel_name).decode("utf-8"))
        except (UnicodeDecodeError, KeyError):
            failures.append("distribution-integrity: unreadable wheel WHEEL metadata")
        else:
            if wheel_metadata.get("Wheel-Version", "").strip() != "1.0":
                failures.append("distribution-integrity: unsupported WHEEL version")
            if wheel_metadata.get("Root-Is-Purelib", "").strip().lower() != "true":
                failures.append("distribution-integrity: wheel must be pure Python")
            if "py3-none-any" not in {value.strip() for value in wheel_metadata.get_all("Tag", ())}:
                failures.append("distribution-integrity: wheel tag must include py3-none-any")
            if not wheel_metadata.get("Generator", "").strip():
                failures.append("distribution-integrity: WHEEL generator is missing")

    record_name = f"{EXPECTED_METADATA_ROOT}/RECORD"
    if record_name not in members:
        return failures
    try:
        rows = list(csv.reader(io.StringIO(archive.read(record_name).decode("utf-8")), strict=True))
    except (UnicodeDecodeError, csv.Error, KeyError):
        return failures + ["distribution-integrity: unreadable wheel RECORD"]
    if any(len(row) != 3 for row in rows):
        return failures + ["distribution-integrity: wheel RECORD rows must have three fields"]
    recorded_members = [row[0] for row in rows if row]
    if len(recorded_members) != len(set(recorded_members)) or set(recorded_members) != set(members):
        failures.append("distribution-integrity: wheel RECORD does not enumerate exact members")
        return failures
    for path, digest, size in rows:
        content = archive.read(path)
        if path == record_name:
            expected_digest = ""
            expected_size = ""
        else:
            encoded = base64.urlsafe_b64encode(hashlib.sha256(content).digest())
            expected_digest = f"sha256={encoded.decode().rstrip('=')}"
            expected_size = str(len(content))
        if digest != expected_digest or size != expected_size:
            failures.append(f"distribution-integrity: wheel RECORD hash or size mismatch: {path}")
    return failures


def _requirement_name(requirement: str) -> str | None:
    match = _REQUIREMENT_NAME.match(requirement)
    return _normalize_distribution_name(match.group(1)) if match else None


def _normalize_distribution_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _has_extra_marker(requirement: str) -> bool:
    _, separator, marker = requirement.partition(";")
    return bool(separator and re.search(r"\bextra\b", marker, flags=re.IGNORECASE))


def _has_invalid_archive_path(name: str) -> bool:
    parts = name.replace("\\", "/").split("/")
    return name.startswith(("/", "\\")) or ".." in parts or any(not part for part in parts)


__all__ = [
    "EXPECTED_DISTRIBUTION_NAME",
    "EXPECTED_DISTRIBUTION_VERSION",
    "EXPECTED_METADATA_ROOT",
    "ALLOWED_METADATA_FILES",
    "REQUIRED_METADATA_FILES",
    "FORBIDDEN_ROOTS",
    "OPTIONAL_DEPENDENCY_NAMES",
    "REQUIRED_ROOTS",
    "REQUIRED_EXTRAS",
    "REQUIRED_RUNTIME_DEPENDENCY_NAMES",
    "REQUIRED_RUNTIME_FILES",
    "distribution_failures",
]
