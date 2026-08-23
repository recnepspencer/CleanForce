from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

STRICT_MODEL_CONFIG = ConfigDict(
    extra="forbid",
    frozen=True,
    strict=True,
    arbitrary_types_allowed=False,
    validate_assignment=True,
)

INPUT_MODEL_CONFIG = ConfigDict(
    extra="forbid",
    frozen=True,
    strict=False,
    arbitrary_types_allowed=False,
    validate_assignment=True,
)

StatusValueT = TypeVar("StatusValueT")


class StrictContract(BaseModel):
    model_config = STRICT_MODEL_CONFIG


class InputContract(StrictContract):
    model_config = INPUT_MODEL_CONFIG


class RequestPayloadContract(InputContract):
    pass


class RequestQueryContract(InputContract):
    pass


class ProjectionContract(StrictContract):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        arbitrary_types_allowed=False,
        validate_assignment=True,
        from_attributes=True,
    )


class StatusContract(StrictContract, Generic[StatusValueT]):
    status: StatusValueT
