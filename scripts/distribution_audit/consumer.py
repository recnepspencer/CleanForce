"""Run the example consumer from an isolated, wheel-only installation."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_ROOT = REPOSITORY_ROOT / "examples" / "django_consumer"
PROBE_SOURCE = REPOSITORY_ROOT / "tests" / "fixtures" / "wheel_consumer" / "probe.py"
PROBE_SUPPORT_SOURCES = (
    REPOSITORY_ROOT / "tests" / "fixtures" / "wheel_consumer" / "probe_authentication.py",
    REPOSITORY_ROOT / "tests" / "fixtures" / "wheel_consumer" / "probe_impersonation.py",
)
OPTIONAL_SAML_PROBE_SOURCE = (
    REPOSITORY_ROOT / "tests" / "fixtures" / "wheel_consumer" / "probe_optional_saml.py"
)
SAML_CERT_SOURCE = REPOSITORY_ROOT / "tests" / "fixtures" / "saml" / "idp-cert.pem"


def consumer_failures(distribution: Path) -> list[str]:
    """Return diagnostics from the external consumer proof for ``distribution``."""

    if not distribution.is_file():
        return [f"distribution-integrity: missing artifact {distribution}"]
    if (
        not EXAMPLE_ROOT.is_dir()
        or not PROBE_SOURCE.is_file()
        or not all(path.is_file() for path in PROBE_SUPPORT_SOURCES)
        or not OPTIONAL_SAML_PROBE_SOURCE.is_file()
        or not SAML_CERT_SOURCE.is_file()
    ):
        return ["distribution-integrity: clean consumer fixture is incomplete"]

    with tempfile.TemporaryDirectory(prefix="cleanforce-wheel-consumer-") as temporary:
        root = Path(temporary)
        environment_root = root / "venv"
        consumer_root = root / "consumer"
        try:
            environment = clean_subprocess_environment()
            _create_virtual_environment(environment_root, environment)
            stage_consumer(consumer_root)
            python = virtual_environment_python(environment_root)

            failure = _run_consumer_command(
                [
                    python,
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    "--disable-pip-version-check",
                    "--no-cache-dir",
                    str(distribution.resolve()),
                ],
                cwd=consumer_root,
                environment=environment,
                label="wheel installation",
            )
            if failure:
                return [failure]

            for command, label in (
                (
                    [python, "manage.py", "check", "--fail-level", "WARNING"],
                    "Django checks",
                ),
                (
                    [python, "manage.py", "makemigrations", "--check", "--dry-run"],
                    "migration drift check",
                ),
                ([python, "_wheel_consumer_probe.py"], "runtime consumer probe"),
            ):
                failure = _run_consumer_command(
                    command,
                    cwd=consumer_root,
                    environment=environment,
                    label=label,
                )
                if failure:
                    return [failure]

            saml_requirement = (
                f"cleanforce-backend-platform[saml] @ {distribution.resolve().as_uri()}"
            )
            failure = _run_consumer_command(
                [
                    python,
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    "--disable-pip-version-check",
                    "--no-cache-dir",
                    saml_requirement,
                ],
                cwd=consumer_root,
                environment=environment,
                label="optional SAML extra installation",
            )
            if failure:
                return [failure]
            failure = _run_consumer_command(
                [python, "_wheel_consumer_saml_probe.py"],
                cwd=consumer_root,
                environment=environment,
                label="optional SAML consumer probe",
            )
            if failure:
                return [failure]
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            return [f"distribution-integrity: clean consumer setup failed: {exc}"]
    return []


def _create_virtual_environment(
    environment_root: Path,
    environment: dict[str, str],
) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "venv",
            "--clear",
            str(environment_root),
        ],
        cwd=environment_root.parent,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return
    output = "\n".join((result.stdout + result.stderr).splitlines()[-30:]).strip()
    detail = f": {output}" if output else ""
    raise RuntimeError(
        f"fresh virtual environment creation failed with exit code {result.returncode}{detail}"
    )


def stage_consumer(destination: Path) -> Path:
    """Copy only the runnable consumer fixture into an external directory."""

    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        EXAMPLE_ROOT,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.py[cod]", "*.sqlite3*", "staticfiles"),
    )
    shutil.copy2(PROBE_SOURCE, destination / "_wheel_consumer_probe.py")
    for source in PROBE_SUPPORT_SOURCES:
        shutil.copy2(source, destination / source.name)
    shutil.copy2(OPTIONAL_SAML_PROBE_SOURCE, destination / "_wheel_consumer_saml_probe.py")
    shutil.copy2(SAML_CERT_SOURCE, destination / "_wheel_consumer_idp_cert.pem")
    return destination


def clean_subprocess_environment(base: dict[str, str] | None = None) -> dict[str, str]:
    """Remove checkout/import leakage from a subprocess environment."""

    environment = dict(os.environ if base is None else base)
    for key in tuple(environment):
        upper_key = key.upper()
        if upper_key in {
            "DJANGO_SETTINGS_MODULE",
            "PYTHONHOME",
            "PYTHONPATH",
            "PYTHONUSERBASE",
            "VIRTUAL_ENV",
        } or upper_key.startswith("IDENTITY_PROVIDER_"):
            environment.pop(key, None)
    environment["PYTHONNOUSERSITE"] = "1"
    return environment


def virtual_environment_python(environment_root: Path) -> Path:
    relative = Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")
    return environment_root / relative


def _run_consumer_command(
    command: list[Path | str],
    *,
    cwd: Path,
    environment: dict[str, str],
    label: str,
) -> str | None:
    try:
        result = subprocess.run(
            [str(part) for part in command],
            cwd=cwd,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        return f"distribution-integrity: clean consumer {label} could not start: {exc}"
    if result.returncode == 0:
        return None
    output = "\n".join((result.stdout + result.stderr).splitlines()[-30:]).strip()
    detail = f": {output}" if output else ""
    return (
        f"distribution-integrity: clean consumer {label} failed "
        f"with exit code {result.returncode}{detail}"
    )


__all__ = [
    "EXAMPLE_ROOT",
    "PROBE_SOURCE",
    "clean_subprocess_environment",
    "consumer_failures",
    "stage_consumer",
    "virtual_environment_python",
]
