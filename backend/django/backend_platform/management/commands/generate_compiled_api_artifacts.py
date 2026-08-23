"""Write, or verify, the artifacts a compiled HTTP API generates.

The API is named by a dotted factory path rather than looked up in a registry
here. A registry would put production code in the position of knowing about the
sample application it is proved with, and the direction of that dependency is
exactly backwards; a factory argument keeps the command indifferent to which
compiled API it is asked about.

`--check` exists so drift is a build failure rather than something a reviewer
notices. It compares without writing, so running the check cannot be what makes
the check pass.
"""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from backend_platform.http.artifacts import artifact_drift, write_artifacts
from backend_platform.http.definitions import CompiledHttpApi

DEFAULT_ROOT = "generated"


class Command(BaseCommand):
    help = "Generate the OpenAPI document and TypeScript client for a compiled HTTP API."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument(
            "factory",
            help="Dotted path to a zero-argument factory, as module:attribute.",
        )
        parser.add_argument(
            "--root",
            default=DEFAULT_ROOT,
            help="Directory the artifacts are written beneath.",
        )
        parser.add_argument(
            "--check",
            action="store_true",
            help="Fail if the checked-in artifacts differ from what the API compiles to.",
        )

    def handle(self, *args: object, **options: object) -> None:
        api = _load_api(str(options["factory"]))
        root = Path(str(options.get("root") or DEFAULT_ROOT))
        if bool(options.get("check")):
            self._check(api, root)
            return
        for written in write_artifacts(api, root):
            self.stdout.write(str(written))

    def _check(self, api: CompiledHttpApi, root: Path) -> None:
        drifted = artifact_drift(api, root)
        if drifted:
            raise CommandError(
                "generated artifacts are stale, regenerate them: " + ", ".join(drifted)
            )
        self.stdout.write("generated artifacts match the compiled API")


def _load_api(factory_path: str) -> CompiledHttpApi:
    module_name, separator, attribute = factory_path.partition(":")
    if not separator:
        raise CommandError(f"factory {factory_path!r} must be written as module:attribute")
    try:
        factory: Callable[[], object] = getattr(import_module(module_name), attribute)
    except (ImportError, AttributeError) as error:
        raise CommandError(f"could not load factory {factory_path!r}: {error}") from error
    api = factory()
    if not isinstance(api, CompiledHttpApi):
        raise CommandError(f"factory {factory_path!r} did not return a CompiledHttpApi")
    return api
