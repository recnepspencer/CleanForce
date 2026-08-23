"""Enforce the CleanForce 400-line limit for handwritten executable source."""

from __future__ import annotations

import argparse
from pathlib import Path

LIMIT = 400
ROOTS = ("backend", "examples", "tests", "scripts")
SUFFIXES = frozenset({".py", ".js", ".mjs", ".ts", ".tsx", ".ps1", ".sh"})
IGNORED_PARTS = frozenset({"__pycache__", ".pytest_cache", ".venv", "venv", "node_modules"})


def composition_failures(repository_root: Path) -> list[str]:
    failures: list[str] = []
    for root_name in ROOTS:
        root = repository_root / root_name
        if not root.exists():
            continue
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file()):
            if path.suffix.lower() not in SUFFIXES or any(
                part in IGNORED_PARTS for part in path.parts
            ):
                continue
            try:
                line_count = len(path.read_text(encoding="utf-8-sig").splitlines())
            except (OSError, UnicodeDecodeError) as exc:
                failures.append(
                    f"composition: cannot read {path.relative_to(repository_root)}: {exc}"
                )
                continue
            if line_count > LIMIT:
                failures.append(
                    f"composition: {path.relative_to(repository_root).as_posix()} has "
                    f"{line_count} lines; limit is {LIMIT}"
                )
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    failures = composition_failures(parser.parse_args(argv).repository_root.resolve())
    if failures:
        print("composition-invalid")
        print("\n".join(failures))
        return 1
    print("composition-valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
