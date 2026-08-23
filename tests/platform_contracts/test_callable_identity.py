from __future__ import annotations

import pytest
from backend_platform.compiler.callable_identity import callable_identity

pytestmark = pytest.mark.unit


def _configured_reader(value: str):
    def read() -> str:
        return value

    read.__module__ = "tests.platform_contracts.contract_subject"
    return read


def test_callable_identity_includes_destination_configuration() -> None:
    first = callable_identity(_configured_reader("first"))
    same = callable_identity(_configured_reader("first"))
    changed = callable_identity(_configured_reader("second"))

    assert first == same
    assert changed != first
