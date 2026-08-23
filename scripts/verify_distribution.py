"""Verify a CleanForce wheel and an external wheel-only Django consumer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from scripts.distribution_audit.consumer import consumer_failures
    from scripts.distribution_audit.wheel import distribution_failures
except ModuleNotFoundError as exc:
    if exc.name != "scripts":
        raise
    from distribution_audit.consumer import consumer_failures
    from distribution_audit.wheel import distribution_failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("distribution", type=Path)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument(
        "--static-only",
        action="store_true",
        help="inspect wheel contents without creating the clean consumer environment",
    )
    args = parser.parse_args(argv)
    repository_root = Path(__file__).resolve().parents[1]
    failures = distribution_failures(
        args.distribution.resolve(),
        repository_root=repository_root,
    )
    if not failures and not args.static_only:
        failures.extend(consumer_failures(args.distribution.resolve()))
    if args.format == "json":
        print(json.dumps({"distribution": str(args.distribution), "failures": failures}, indent=2))
    else:
        if failures:
            print("distribution-invalid")
            for failure in failures:
                print(failure)
        else:
            print("distribution-valid")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
