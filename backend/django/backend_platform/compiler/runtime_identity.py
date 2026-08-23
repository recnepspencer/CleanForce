"""Semantic identity of the runtime authorities that execute compiled plans."""

from __future__ import annotations

import hashlib
from pathlib import Path


def runtime_authority_manifest() -> tuple[tuple[str, str], ...]:
    root = Path(__file__).resolve().parents[1]
    paths = (
        "authorization/_issuance.py",
        "authorization/decision_validation.py",
        "authorization/fact_validation.py",
        "compiler/operations.py",
        "dependencies/compiler.py",
        "execution/_issuance.py",
        "execution/_context_issuance.py",
        "execution/admission.py",
        "execution/channel.py",
        "execution/context_admission.py",
        "execution/executor.py",
        "execution/mutations.py",
        "persistence/compiler.py",
    )
    return tuple(
        (relative, hashlib.sha256((root / relative).read_bytes()).hexdigest()) for relative in paths
    )


__all__ = ["runtime_authority_manifest"]
