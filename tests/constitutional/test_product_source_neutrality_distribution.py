from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _write_wheel(
    path: Path,
    metadata: bytes,
    extra_members: dict[str, bytes] | None = None,
) -> None:
    root = "cleanforce_backend_platform-0.1.0.dist-info"
    members = {
        "backend_platform/__init__.py": b"",
        "backend_platform/migrations/__init__.py": b"",
        "backend_platform/migrations/0001_initial.py": b"",
        "cleanforce_identity/__init__.py": b"",
        "cleanforce_identity/migrations/__init__.py": b"",
        "cleanforce_identity/migrations/0001_initial.py": b"",
        "cleanforce_identity/migrations/0002_reauth_consumption.py": b"",
        f"{root}/METADATA": metadata,
        f"{root}/WHEEL": (
            b"Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        ),
        f"{root}/entry_points.txt": b"",
        f"{root}/top_level.txt": b"backend_platform\ncleanforce_identity\n",
    }
    members.update(extra_members or {})
    record = f"{root}/RECORD"
    rows = []
    for member, content in members.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).decode().rstrip("=")
        rows.append(f"{member},sha256={digest},{len(content)}")
    rows.append(f"{record},,")
    members[record] = ("\n".join(rows) + "\n").encode()
    with zipfile.ZipFile(path, "w") as archive:
        for member, content in members.items():
            archive.writestr(member, content)


def _run_static_audit(wheel: Path) -> dict[str, object]:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/verify_distribution.py"),
            str(wheel),
            "--static-only",
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    payload = json.loads(result.stdout)
    payload["returncode"] = result.returncode
    return payload


def test_distribution_rejects_source_branded_wheel_metadata(tmp_path: Path) -> None:
    wheel = tmp_path / "source-branded.whl"
    _write_wheel(
        wheel,
        b"Metadata-Version: 2.3\n"
        b"Name: cleanforce-backend-platform\n"
        b"Version: 0.1.0\n"
        b"Summary: AuST backend platform\n"
        b"Requires-Python: >=3.13,<3.14\n",
    )

    payload = _run_static_audit(wheel)

    assert payload["returncode"] != 0
    assert any(
        "product-neutrality.forbidden-metadata" in failure
        and "cleanforce_backend_platform-0.1.0.dist-info/METADATA" in failure
        for failure in payload["failures"]
    )


@pytest.mark.parametrize(
    ("member", "content"),
    [
        ("backend_platform/routes.json", b'{"route_prefix": "qms/"}\n'),
        ("backend_platform/branding.svg", b'<svg aria-label="workplace"></svg>\n'),
    ],
)
def test_distribution_rejects_forbidden_runtime_resource_strings(
    tmp_path: Path,
    member: str,
    content: bytes,
) -> None:
    wheel = tmp_path / "resource-branded.whl"
    _write_wheel(
        wheel,
        b"Metadata-Version: 2.3\n"
        b"Name: cleanforce-backend-platform\n"
        b"Version: 0.1.0\n"
        b"Requires-Python: >=3.13,<3.14\n"
        b"Requires-Dist: django\n"
        b"Requires-Dist: django-ninja\n"
        b"Requires-Dist: openapi-spec-validator\n"
        b"Requires-Dist: pillow\n"
        b"Requires-Dist: pydantic\n"
        b"Requires-Dist: requests\n"
        b"Requires-Dist: watchfiles\n"
        b"Provides-Extra: saml\n",
        {member: content},
    )

    payload = _run_static_audit(wheel)

    assert payload["returncode"] != 0
    assert any(
        "product-neutrality.forbidden-runtime-resource" in failure and member in failure
        for failure in payload["failures"]
    )
