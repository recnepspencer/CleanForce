from __future__ import annotations

from pydantic import ValidationError

from backend_platform.requests.contracts import RequestContract
from backend_platform.requests.errors import RequestValidationError


def construct_request(request_type: type[RequestContract], /, **kwargs: object) -> RequestContract:
    return request_type.model_construct(**kwargs)


def instantiate_request(
    request_type: type[RequestContract], /, **kwargs: object
) -> RequestContract:
    try:
        return request_type(**kwargs)
    except ValidationError as exc:
        error_details = tuple(exc.errors(include_url=False, include_input=False))
        raise RequestValidationError(str(exc), errors=error_details) from exc


__all__ = ["construct_request", "instantiate_request"]
