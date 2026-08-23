from __future__ import annotations

from collections.abc import Callable
from enum import Enum

from pydantic import ConfigDict

from backend_platform.contracts import StrictContract

RequestRuleHandler = Callable[["RequestRuleContext"], dict[str, object] | str | None]


class RequestRule(StrictContract):
    kind: str
    value: object | None = None
    label: str | None = None
    handler: RequestRuleHandler | None = None

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        arbitrary_types_allowed=True,
        validate_assignment=True,
    )


class RequestFieldRules(StrictContract):
    field: str
    rules: tuple[RequestRule, ...]


class RequestRuleContext(StrictContract):
    request: object
    field: str
    rule: RequestRule
    resolved_value: object
    resolved_values: tuple[object, ...]

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        arbitrary_types_allowed=True,
        validate_assignment=True,
    )


def required() -> RequestRule:
    return RequestRule(kind="required")


def optional() -> RequestRule:
    return RequestRule(kind="optional")


def sometimes() -> RequestRule:
    return RequestRule(kind="sometimes")


def nullable() -> RequestRule:
    return RequestRule(kind="nullable")


def array() -> RequestRule:
    return RequestRule(kind="array")


def minimum(value: int | float) -> RequestRule:
    return RequestRule(kind="min", value=value)


def maximum(value: int | float) -> RequestRule:
    return RequestRule(kind="max", value=value)


def enum(enum_type: type[Enum]) -> RequestRule:
    return RequestRule(kind="enum", value=enum_type)


def custom(label: str, handler: RequestRuleHandler) -> RequestRule:
    return RequestRule(kind="custom", label=label, handler=handler)


def field_rules(field: str, *rules: RequestRule) -> RequestFieldRules:
    return RequestFieldRules(field=field, rules=tuple(rules))


__all__ = [
    "RequestRuleContext",
    "RequestFieldRules",
    "RequestRuleHandler",
    "RequestRule",
    "array",
    "custom",
    "enum",
    "field_rules",
    "minimum",
    "maximum",
    "nullable",
    "optional",
    "required",
    "sometimes",
]
