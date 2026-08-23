from __future__ import annotations

from pathlib import Path

from scripts.verify_package_boundaries import boundary_failures

ROOT = Path(__file__).resolve().parents[2]
DJANGO_ROOT = ROOT / "backend" / "django"


def test_runtime_roots_and_dependency_direction_match_the_destination() -> None:
    platform_root = DJANGO_ROOT / "backend_platform"
    assert platform_root.is_dir()
    assert (DJANGO_ROOT / "cleanforce_identity").is_dir()
    assert not (platform_root / "access").exists()
    assert not (platform_root / "authz").exists()
    assert not (DJANGO_ROOT / "apps" / "identity").exists()
    assert not (DJANGO_ROOT / "config").exists()
    assert boundary_failures(ROOT) == []


def test_boundary_checker_rejects_static_and_unresolved_dynamic_reverse_edges(
    tmp_path: Path,
) -> None:
    platform_root = tmp_path / "backend/django/backend_platform"
    identity_root = tmp_path / "backend/django/cleanforce_identity"
    platform_root.mkdir(parents=True)
    identity_root.mkdir(parents=True)
    (platform_root / "requests").mkdir()
    (platform_root / "resources").mkdir()
    (platform_root / "bad.py").write_text(
        "from cleanforce_identity.facade import current_identity\n"
        "from tests.fixtures import consumer_setup\n"
        "from importlib import import_module\n"
        "def load(module_name):\n"
        "    return import_module(module_name)\n",
        encoding="utf-8",
    )
    (identity_root / "bad.py").write_text(
        "from backend_platform.authorization.runtime.context import build_self_actor_context\n",
        encoding="utf-8",
    )
    identity_sibling = identity_root / "impersonation" / "bad.py"
    identity_sibling.parent.mkdir()
    identity_sibling.write_text(
        "from ..authentication.services import perform_logout\n",
        encoding="utf-8",
    )
    (platform_root / "requests" / "bad.py").write_text(
        "from backend_platform.api import create_api\n",
        encoding="utf-8",
    )
    (platform_root / "resources" / "bad.py").write_text(
        "from ninja import Schema\n",
        encoding="utf-8",
    )

    failures = boundary_failures(tmp_path)

    assert any("backend_platform imports identity" in failure for failure in failures)
    assert any("runtime imports repository-only code" in failure for failure in failures)
    assert any("requests imports the API adapter" in failure for failure in failures)
    assert any("resources imports transport behavior" in failure for failure in failures)
    assert any("cleanforce_identity imports platform internals" in failure for failure in failures)
    assert any(
        "imports private authentication module" in failure and "impersonation/bad.py" in failure
        for failure in failures
    )
    assert any("unresolved dynamic import" in failure for failure in failures)
