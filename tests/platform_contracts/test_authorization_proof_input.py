from __future__ import annotations

import backend_platform.operations as operations
import pytest
from backend_platform.authorization import AuthorizationProof
from backend_platform.dependencies.compiler import handler_dependencies


class ExampleInput:
    pass


def authorized_handler(request: AuthorizationProof[ExampleInput]) -> None:
    del request


def unwrapped_handler(request: ExampleInput) -> None:
    del request


def test_operation_handlers_require_the_canonical_authorization_proof() -> None:
    assert handler_dependencies(authorized_handler, AuthorizationProof) == ()

    with pytest.raises(
        TypeError,
        match=r"first parameter must be AuthorizationProof\[Input\]",
    ):
        handler_dependencies(unwrapped_handler, AuthorizationProof)

    assert not hasattr(operations, "AuthorizedInput")
