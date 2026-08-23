from __future__ import annotations

from pathlib import Path

from scripts.verify_composition import composition_failures

ROOT = Path(__file__).resolve().parents[2]


def test_current_executable_sources_respect_the_line_limit() -> None:
    assert composition_failures(ROOT) == []


def test_line_limit_rejects_one_oversized_executable_file(tmp_path: Path) -> None:
    target = tmp_path / "backend" / "oversized.py"
    target.parent.mkdir(parents=True)
    target.write_text("pass\n" * 401, encoding="utf-8")

    assert composition_failures(tmp_path) == [
        "composition: backend/oversized.py has 401 lines; limit is 400"
    ]
