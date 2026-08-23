"""Generate or check OpenAPI for the governed API in the root URL configuration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.urls import get_resolver
from ninja import NinjaAPI
from openapi_spec_validator import validate

DEFAULT_OUTPUT = "generated/openapi.json"


class Command(BaseCommand):
    help = "Generate OpenAPI from the root URL configuration's governed CleanForce API."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--output", default=DEFAULT_OUTPUT)
        parser.add_argument(
            "--check",
            action="store_true",
            help="Fail instead of writing when the generated document differs from --output.",
        )

    def handle(self, *args: object, **options: object) -> None:
        del args
        api = _load_root_api()
        content = _render_openapi(api)
        output = Path(str(options.get("output") or DEFAULT_OUTPUT))
        if bool(options.get("check")):
            if not output.is_file() or output.read_text(encoding="utf-8") != content:
                raise CommandError(f"generated OpenAPI is stale: {output}")
            self.stdout.write("generated OpenAPI matches the governed API")
            return
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content, encoding="utf-8", newline="\n")
        self.stdout.write(str(output))


def _load_root_api() -> NinjaAPI:
    root_urlconf = getattr(settings, "ROOT_URLCONF", "")
    if not isinstance(root_urlconf, str) or not root_urlconf:
        raise CommandError("ROOT_URLCONF must name the module that owns the governed API")
    try:
        module = get_resolver().urlconf_module
    except Exception as exc:
        raise CommandError(f"could not resolve ROOT_URLCONF {root_urlconf!r}: {exc}") from exc
    candidates = {
        id(value): value for value in vars(module).values() if isinstance(value, NinjaAPI)
    }
    if len(candidates) != 1:
        raise CommandError(
            f"ROOT_URLCONF {root_urlconf!r} must expose exactly one governed NinjaAPI; "
            f"found {len(candidates)}"
        )
    return next(iter(candidates.values()))


def _render_openapi(api: NinjaAPI) -> str:
    try:
        _ = api.urls
        runtime_document = cast(dict[str, Any], api.get_openapi_schema())
        document = cast(dict[str, Any], json.loads(json.dumps(runtime_document)))
        validate(document)
    except Exception as exc:
        raise CommandError(f"could not generate governed OpenAPI: {exc}") from exc
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


__all__ = ["Command"]
