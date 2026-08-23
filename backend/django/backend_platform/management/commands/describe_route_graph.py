from __future__ import annotations

import json
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from backend_platform.api import route_manifest_view
from backend_platform.api.composition import configured_api


class Command(BaseCommand):
    help = "Describe the compiled backend_platform route graph from the canonical manifest."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument(
            "--format",
            choices=("text", "json", "markdown"),
            default="text",
            help="Render the route graph as plain text or JSON.",
        )
        parser.add_argument(
            "--conflicts-only",
            action="store_true",
            help="Only render route conflicts.",
        )

    def handle(self, *args: object, **options: object) -> None:
        try:
            api = configured_api()
        except Exception as exc:  # pragma: no cover - startup failure path
            raise CommandError(f"Could not resolve the consumer API: {exc}") from exc

        view = route_manifest_view(api)
        output_format = str(options.get("format") or "text")
        conflicts_only = bool(options.get("conflicts_only"))

        if output_format == "json":
            payload = view.to_dict()
            if conflicts_only:
                payload = {"summary": view.summary(), "conflicts": view.conflicts()}
            self.stdout.write(json.dumps(payload, indent=2, sort_keys=True))
            return

        if output_format == "markdown":
            if conflicts_only:
                self.stdout.write(self._conflicts_markdown(view))
                return
            self.stdout.write(view.markdown())
            return

        self.stdout.write(
            "Route graph summary: "
            f"{view.declaration_count()} declarations, "
            f"{view.compiled_path_count()} compiled paths, "
            f"{view.conflict_count()} conflicts"
        )
        if conflicts_only:
            self._write_conflicts(view.conflicts())
            return

        self.stdout.write("")
        self.stdout.write("Compiled paths")
        for compiled in view.compiled():
            methods = ", ".join(compiled["methods"])
            self.stdout.write(
                f"  {compiled['path']} [{methods}] ({compiled['operation_count']} operations)"
            )

        self.stdout.write("")
        self.stdout.write("Conflicts")
        self._write_conflicts(view.conflicts())

    def _write_conflicts(self, conflicts: tuple[dict[str, Any], ...]) -> None:
        if not conflicts:
            self.stdout.write("  none")
            return
        for conflict in conflicts:
            left = conflict["left"]
            right = conflict["right"]
            self.stdout.write(
                "  "
                f"{conflict['kind']}: "
                f"{left['method']} {left['path']} ({left['file']}:{left['line']}) "
                f"<-> {right['method']} {right['path']} ({right['file']}:{right['line']})"
            )

    def _conflicts_markdown(self, view) -> str:  # type: ignore[no-untyped-def]
        lines = [
            "# Route Graph Conflicts",
            "",
            f"- Conflict count: {view.conflict_count()}",
            "",
        ]
        conflicts = view.conflicts()
        if not conflicts:
            lines.append("- none")
            return "\n".join(lines)
        for conflict in conflicts:
            lines.append(
                f"- `{conflict['kind']}`: "
                f"`{conflict['left']['method']} {conflict['left']['path']}` "
                f"<-> `{conflict['right']['method']} {conflict['right']['path']}`"
            )
        return "\n".join(lines)
