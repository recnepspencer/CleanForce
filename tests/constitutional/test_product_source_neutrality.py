from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from scripts.product_neutrality.policy import GOVERNED_PATHS

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = (
    ROOT
    / "tests/fixtures/invalid/product_source_neutrality/backend/django/backend_platform/leak.py"
)


def _run_checker(
    repository_root: Path,
) -> tuple[subprocess.CompletedProcess[str], dict[str, object]]:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/verify_product_neutrality.py"),
            "--repository-root",
            str(repository_root),
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return result, json.loads(result.stdout)


def test_current_repository_is_product_neutral() -> None:
    result, payload = _run_checker(ROOT)

    assert result.returncode == 0
    assert payload["valid"] is True


def test_checker_rejects_a_forbidden_runtime_import(tmp_path: Path) -> None:
    for relative in GOVERNED_PATHS:
        source = ROOT / relative
        destination = tmp_path / relative
        if source.is_dir():
            destination.mkdir(parents=True)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    shutil.copy2(FIXTURE, tmp_path / "backend/django/backend_platform/leak.py")

    result, payload = _run_checker(tmp_path)

    assert result.returncode != 0
    assert any(
        item["code"] == "product-neutrality.forbidden-import"
        and item["path"] == "backend/django/backend_platform/leak.py"
        for item in payload["diagnostics"]
    )
