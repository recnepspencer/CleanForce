"""Runtime consumer checks executed only from the isolated wheel installation."""

from __future__ import annotations

import importlib
import os
import site
import sys
from pathlib import Path

import django
from probe_authentication import (
    run_authenticated_checks,
    run_provider_configuration_checks,
)
from probe_impersonation import run_impersonation_check

_INITIAL_ENVIRONMENT_KEYS = frozenset(key.upper() for key in os.environ)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django.setup()


def main() -> int:
    _assert_isolated_runtime("backend_platform")
    _assert_isolated_runtime("cleanforce_identity")
    _assert_public_composition()
    run_provider_configuration_checks(_INITIAL_ENVIRONMENT_KEYS)

    from django.core.management import call_command

    call_command("migrate", interactive=False, verbosity=0)
    run_authenticated_checks()
    run_impersonation_check()
    return 0


def _assert_isolated_runtime(module_name: str) -> None:
    module = importlib.import_module(module_name)
    origin = Path(module.__file__).resolve()
    virtual_environment = Path(sys.prefix).resolve()
    if not origin.is_relative_to(virtual_environment):
        raise AssertionError(f"{module_name} was imported outside the clean virtual environment")
    if origin.is_relative_to(Path.cwd().resolve()):
        raise AssertionError(f"{module_name} was imported from the consumer checkout")
    if os.getenv("PYTHONPATH") or os.getenv("PYTHONHOME"):
        raise AssertionError("Python checkout path leakage is enabled")
    if site.ENABLE_USER_SITE:
        raise AssertionError("the clean consumer still has user-site imports enabled")


def _assert_public_composition() -> None:
    from backend_platform.api import create_api, register_route_graph_endpoint
    from cleanforce_identity.api import router

    if not callable(create_api) or not callable(register_route_graph_endpoint):
        raise AssertionError("the public API composition facade is incomplete")
    if router is None:
        raise AssertionError("the identity router is not available")

    from django.test import Client

    client = Client()
    denied = client.get("/api/consumer/items/example-1")
    if denied.status_code != 403:
        raise AssertionError(f"consumer policy denial was not enforced: {denied.status_code}")
    allowed = client.get(
        "/api/consumer/items/example-1",
        headers={"X-Consumer-Access": "allow"},
    )
    if allowed.status_code != 200 or allowed.json().get("item_id") != "example-1":
        raise AssertionError(
            f"consumer operation did not compose through public APIs: {allowed.content!r}"
        )


if __name__ == "__main__":
    raise SystemExit(main())
