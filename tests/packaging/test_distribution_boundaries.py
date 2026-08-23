from __future__ import annotations

import base64
import hashlib
import io
import tarfile
import zipfile
from pathlib import Path

from scripts.distribution_audit.sdist import EXPECTED_ROOT, sdist_failures
from scripts.verify_distribution import distribution_failures

_BASE_METADATA = (
    "Metadata-Version: 2.3\n"
    "Name: cleanforce-backend-platform\n"
    "Version: 0.1.0\n"
    "Requires-Python: >=3.13,<3.14\n"
    "Requires-Dist: Django<6.0,>=5.2\n"
    "Requires-Dist: django-ninja<2.0,>=1.4\n"
    "Requires-Dist: openapi-spec-validator<1.0,>=0.7\n"
    "Requires-Dist: Pillow<13.0,>=10.0\n"
    "Requires-Dist: pydantic[email]<3.0,>=2.9\n"
    "Requires-Dist: requests<3.0,>=2.32\n"
    "Requires-Dist: watchfiles<2.0,>=0.24\n"
    "Provides-Extra: saml\n"
    'Requires-Dist: python3-saml<2.0,>=1.16; extra == "saml"\n'
)
_RUNTIME_MEMBERS = (
    "backend_platform/__init__.py",
    "backend_platform/migrations/__init__.py",
    "backend_platform/migrations/0001_initial.py",
    "cleanforce_identity/__init__.py",
    "cleanforce_identity/migrations/__init__.py",
    "cleanforce_identity/migrations/0001_initial.py",
    "cleanforce_identity/migrations/0002_reauth_consumption.py",
)


def _write_sdist_member(archive: tarfile.TarFile, name: str) -> None:
    member = tarfile.TarInfo(f"{EXPECTED_ROOT}/{name}")
    member.size = 0
    archive.addfile(member, io.BytesIO())


def _wheel(path: Path, *extra_members: str) -> Path:
    metadata_root = "cleanforce_backend_platform-0.1.0.dist-info"
    members = {
        **{name: b"" for name in _RUNTIME_MEMBERS},
        f"{metadata_root}/METADATA": _BASE_METADATA.encode(),
        f"{metadata_root}/WHEEL": (
            b"Wheel-Version: 1.0\n"
            b"Generator: setuptools (test)\n"
            b"Root-Is-Purelib: true\n"
            b"Tag: py3-none-any\n"
        ),
        f"{metadata_root}/entry_points.txt": b"",
        f"{metadata_root}/top_level.txt": b"backend_platform\ncleanforce_identity\n",
        **{name: b"" for name in extra_members},
    }
    record_name = f"{metadata_root}/RECORD"
    rows = []
    for name, content in members.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).decode().rstrip("=")
        rows.append(f"{name},sha256={digest},{len(content)}")
    rows.append(f"{record_name},,")
    members[record_name] = ("\n".join(rows) + "\n").encode()
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return path


def test_sdist_rejects_generated_residue(tmp_path: Path) -> None:
    sdist = tmp_path / "cleanforce.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        for name in (
            "PKG-INFO",
            "README.md",
            "pyproject.toml",
            "backend/django/backend_platform/__init__.py",
            "backend/django/cleanforce_identity/__init__.py",
            "backend/django/backend_platform/__pycache__/leak.pyc",
        ):
            _write_sdist_member(archive, name)

    assert any("generated residue" in failure for failure in sdist_failures(sdist))


def test_distribution_accepts_the_declared_runtime_roots(tmp_path: Path) -> None:
    assert distribution_failures(_wheel(tmp_path / "cleanforce.whl")) == []


def test_distribution_rejects_an_out_of_contract_package_root(tmp_path: Path) -> None:
    wheel = _wheel(tmp_path / "cleanforce.whl", "consumer_config/settings.py")

    assert any("unexpected package roots" in failure for failure in distribution_failures(wheel))


def test_distribution_rejects_a_tampered_record(tmp_path: Path) -> None:
    source = _wheel(tmp_path / "cleanforce.whl")
    tampered = tmp_path / "tampered.whl"
    record_name = "cleanforce_backend_platform-0.1.0.dist-info/RECORD"
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(tampered, "w") as destination:
        for member in original.namelist():
            content = original.read(member)
            if member == record_name:
                rows = content.decode().splitlines()
                name, _, size = rows[0].split(",")
                rows[0] = f"{name},sha256={'A' * 43},{size}"
                content = ("\n".join(rows) + "\n").encode()
            destination.writestr(member, content)

    assert any(
        "RECORD hash or size mismatch" in failure for failure in distribution_failures(tampered)
    )
