"""Strict decoding at JSON-backed persistence boundaries."""

from __future__ import annotations

import json
from typing import TypeVar

from pydantic import BaseModel

ContractT = TypeVar("ContractT", bound=BaseModel)


def decode_stored_contract(
    contract: type[ContractT],
    stored_json: object,
) -> ContractT:
    """Re-enter a persisted JSON value through its canonical contract.

    Database JSON columns return JSON-native lists and scalars.  Passing that
    value through Pydantic's JSON boundary is intentional: strict contracts
    retain strict scalar validation while JSON arrays can become tuple fields,
    UUIDs and datetimes can be restored from their JSON representations, and
    validation errors retain their exact nested paths.
    """

    try:
        encoded = json.dumps(stored_json, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("stored contract must contain only JSON-native values") from error
    return contract.model_validate_json(encoded)


__all__ = ["decode_stored_contract"]
