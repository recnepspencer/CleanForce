"""Verify that the governed CleanForce surface is source/product neutral."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from scripts.product_neutrality.scanner import scan_repository
except ModuleNotFoundError as exc:
    if exc.name != "scripts":
        raise
    from product_neutrality.scanner import scan_repository


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repository-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    result = scan_repository(args.repository_root.resolve())
    if args.format == "json":
        print(json.dumps(result.as_dict(), indent=2, sort_keys=True))
    else:
        print("product-neutrality-valid" if result.valid else "product-neutrality-invalid")
        for diagnostic in result.diagnostics:
            line = f":{diagnostic.line}" if diagnostic.line is not None else ""
            print(f"{diagnostic.code} [{diagnostic.path}{line}]: {diagnostic.message}")
    return 0 if result.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
