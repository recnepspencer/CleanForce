"""Standards validation for the completed OpenAPI 3.1 projection."""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from typing import Any

from openapi_spec_validator import validate
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError

from backend_platform.diagnostics import CompilationDiagnostic


def openapi_document_diagnostics(
    document: Mapping[str, Any],
) -> tuple[CompilationDiagnostic, ...]:
    serialized = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return _serialized_document_diagnostics(serialized)


@lru_cache(maxsize=32)
def _serialized_document_diagnostics(
    serialized: str,
) -> tuple[CompilationDiagnostic, ...]:
    document = json.loads(serialized)
    try:
        validate(document)
    except OpenAPIValidationError as error:
        pointer = "/" + "/".join(_pointer_part(item) for item in error.path)
        return (
            CompilationDiagnostic(
                "http.openapi_invalid",
                f"openapi{pointer}",
                error.message,
                correction="correct the compiled declaration that produced this OpenAPI value",
            ),
        )
    return ()


def _pointer_part(value: object) -> str:
    return str(value).replace("~", "~0").replace("/", "~1")


__all__ = ["openapi_document_diagnostics"]
