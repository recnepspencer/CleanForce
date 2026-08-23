from __future__ import annotations

from uuid import UUID

from backend_platform.api.constants import API_ERROR_CODE_INVALID_PATH_PARAMETER
from backend_platform.api.errors import BadRequestError


def parse_uuid_path_param(raw_value: str, *, parameter_name: str) -> UUID:
    try:
        return UUID(raw_value)
    except ValueError as exc:
        raise BadRequestError(
            f"{parameter_name} must be a valid UUID",
            code=API_ERROR_CODE_INVALID_PATH_PARAMETER,
        ) from exc
