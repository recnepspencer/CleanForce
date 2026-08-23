"""Canonical CleanForce development and release checks."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_ROOTS = ("backend/django", "examples", "tests", "scripts")


def _run(commands: Sequence[tuple[str, Sequence[str]]]) -> int:
    for name, command in commands:
        print(f"check: {name}")
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            print(f"check-failed: {name}", file=sys.stderr)
            return result.returncode
    return 0


def run_fast() -> int:
    return _run(
        (
            ("format", (sys.executable, "-m", "ruff", "format", "--check", *PYTHON_ROOTS)),
            ("lint", (sys.executable, "-m", "ruff", "check", *PYTHON_ROOTS)),
            ("package-boundaries", (sys.executable, "scripts/verify_package_boundaries.py")),
            ("product-neutrality", (sys.executable, "scripts/verify_product_neutrality.py")),
        )
    )


def run_full() -> int:
    if result := run_fast():
        return result
    return _run(
        (
            ("composition", (sys.executable, "scripts/verify_composition.py")),
            ("types", (sys.executable, "-m", "pyright")),
            (
                "django-check",
                (
                    sys.executable,
                    "examples/django_consumer/manage.py",
                    "check",
                    "--fail-level",
                    "WARNING",
                ),
            ),
            (
                "migration-drift",
                (
                    sys.executable,
                    "examples/django_consumer/manage.py",
                    "makemigrations",
                    "--check",
                    "--dry-run",
                ),
            ),
            ("tests", (sys.executable, "-m", "pytest", "-q")),
        )
    )


def run_release() -> int:
    if result := run_full():
        return result
    with tempfile.TemporaryDirectory(prefix="cleanforce-release-") as output:
        output_path = Path(output)
        if result := _run(
            (("build", (sys.executable, "-m", "build", "--outdir", str(output_path))),)
        ):
            return result
        wheels = tuple(output_path.glob("*.whl"))
        sdists = tuple(output_path.glob("*.tar.gz"))
        if len(wheels) != 1:
            print(f"check-failed: expected one wheel, found {len(wheels)}", file=sys.stderr)
            return 1
        if len(sdists) != 1:
            print(f"check-failed: expected one sdist, found {len(sdists)}", file=sys.stderr)
            return 1
        return _run(
            (
                (
                    "sdist-inspection",
                    (sys.executable, "scripts/verify_sdist.py", str(sdists[0])),
                ),
                (
                    "clean-consumer",
                    (sys.executable, "scripts/verify_distribution.py", str(wheels[0])),
                ),
            )
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=("fast", "full", "release"))
    lane = parser.parse_args(argv).lane
    return {"fast": run_fast, "full": run_full, "release": run_release}[lane]()


if __name__ == "__main__":
    raise SystemExit(main())
