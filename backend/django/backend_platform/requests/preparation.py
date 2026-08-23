from __future__ import annotations

from pydantic import ConfigDict

from backend_platform.contracts import StrictContract
from backend_platform.requests.contracts import RequestBindingState


class RequestPreparation(StrictContract):
    payload: object | None = None
    replace_payload: bool = False
    query: object | None = None
    replace_query: bool = False

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        arbitrary_types_allowed=True,
        validate_assignment=True,
    )


def apply_request_preparation(
    binding: RequestBindingState[object, object, object, object],
    preparation: RequestPreparation | None,
) -> RequestBindingState[object, object, object, object]:
    if preparation is None:
        return binding
    payload = binding.payload
    if preparation.replace_payload or payload is None:
        payload = preparation.payload
    query = binding.query
    if preparation.replace_query or query is None:
        query = preparation.query
    return binding.model_copy(update={"payload": payload, "query": query})


__all__ = ["RequestPreparation", "apply_request_preparation"]
