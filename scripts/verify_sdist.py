"""Inspect a CleanForce source distribution without installing it."""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from scripts.distribution_audit.sdist import sdist_failures
except ModuleNotFoundError as exc:
    if exc.name != "scripts":
        raise
    from distribution_audit.sdist import sdist_failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("distribution", type=Path)
    args = parser.parse_args(argv)
    failures = sdist_failures(args.distribution.resolve())
    if failures:
        print("sdist-invalid")
        print("\n".join(failures))
        return 1
    print("sdist-valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
