from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import Enum

from pydantic import BaseModel

from backend_platform.contracts import StrictContract
from backend_platform.requests.errors import RequestValidationError

from .contracts import RequestFieldRules, RequestRule, RequestRuleContext


class ResolvedRuleValue(StrictContract):
    found: bool
    loc: tuple[object, ...]
    value: object | None = None


def validate_request_rules(
    request: object,
    rulesets: Sequence[RequestFieldRules],
) -> tuple[dict[str, object], ...]:
    errors: list[dict[str, object]] = []
    for ruleset in rulesets:
        resolved_values = resolve_rule_values(request, ruleset.field)
        if _has_rule(ruleset, "sometimes", "optional") and not any(
            item.found for item in resolved_values
        ):
            continue
        if _has_rule(ruleset, "required") and (
            not resolved_values or not all(item.found for item in resolved_values)
        ):
            errors.append(
                {
                    "loc": field_loc(ruleset.field),
                    "msg": "Field is required.",
                    "type": "missing",
                }
            )
            continue
        if not resolved_values:
            continue
        nullable_allowed = _has_rule(ruleset, "nullable")
        for resolved_value in resolved_values:
            if not resolved_value.found:
                continue
            if resolved_value.value is None:
                if nullable_allowed:
                    continue
                errors.append(
                    {
                        "loc": resolved_value.loc,
                        "msg": "Field may not be null.",
                        "type": "invalid",
                    }
                )
                continue
            for rule in ruleset.rules:
                if rule.kind in {"required", "optional", "sometimes", "nullable"}:
                    continue
                error = _validate_rule(
                    request=request,
                    field=ruleset.field,
                    rule=rule,
                    resolved_value=resolved_value,
                    resolved_values=resolved_values,
                )
                if error is not None:
                    errors.append(error)
    return tuple(errors)


def resolve_rule_values(request: object, field: str) -> tuple[ResolvedRuleValue, ...]:
    payload_source = getattr(getattr(request, "binding", None), "payload", None)
    root, _, remainder = field.partition(".")
    if root == "payload":
        source = payload_source
        base_loc: tuple[object, ...] = ("payload",)
        path = remainder
    elif root == "query":
        source = getattr(request, "query", None)
        base_loc = ("query",)
        path = remainder
    else:
        source = payload_source
        base_loc = ("payload",)
        path = field
        if source is None:
            source = getattr(request, "query", None)
            base_loc = ("query",)
    if not path:
        return (ResolvedRuleValue(found=source is not None, loc=base_loc, value=source),)
    return tuple(_walk_value(source, split_field_path(path), base_loc))


def field_loc(field: str) -> tuple[object, ...]:
    root, _, remainder = field.partition(".")
    if root in {"payload", "query"}:
        parts = [root]
        if remainder:
            parts.extend(split_field_path(remainder))
        return tuple(parts)
    return ("payload", *split_field_path(field))


def split_field_path(field: str) -> tuple[str, ...]:
    return tuple(segment for segment in field.split(".") if segment)


def _has_rule(ruleset: RequestFieldRules, *kinds: str) -> bool:
    expected = set(kinds)
    return any(rule.kind in expected for rule in ruleset.rules)


def _walk_value(
    source: object | None,
    segments: tuple[str, ...],
    loc: tuple[object, ...],
) -> tuple[ResolvedRuleValue, ...]:
    if not segments:
        return (ResolvedRuleValue(found=True, loc=loc, value=source),)
    if source is None:
        return (ResolvedRuleValue(found=False, loc=(*loc, *segments)),)
    head, *tail = segments
    if head == "*":
        if isinstance(source, Sequence) and not isinstance(source, (str, bytes, bytearray)):
            resolved: list[ResolvedRuleValue] = []
            for index, item in enumerate(source):
                resolved.extend(_walk_value(item, tuple(tail), (*loc, index)))
            return tuple(resolved)
        return (ResolvedRuleValue(found=False, loc=(*loc, "*", *tail)),)
    child, found = _read_child(source, head)
    if not found:
        return (ResolvedRuleValue(found=False, loc=(*loc, head, *tail)),)
    return _walk_value(child, tuple(tail), (*loc, head))


def _read_child(source: object, key: str) -> tuple[object | None, bool]:
    if isinstance(source, BaseModel):
        model_fields = type(source).model_fields
        if key not in model_fields:
            return None, False
        if key not in source.model_fields_set and getattr(source, key, None) is None:
            return None, False
        return getattr(source, key), True
    if isinstance(source, Mapping):
        if key not in source:
            return None, False
        return source[key], True
    if hasattr(source, key):
        return getattr(source, key), True
    return None, False


def _validate_rule(
    *,
    request: object,
    field: str,
    rule: RequestRule,
    resolved_value: ResolvedRuleValue,
    resolved_values: tuple[ResolvedRuleValue, ...],
) -> dict[str, object] | None:
    value = resolved_value.value
    if rule.kind == "array":
        if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
            return {
                "loc": resolved_value.loc,
                "msg": "Field must be an array.",
                "type": "invalid",
            }
        return None
    if rule.kind == "min":
        threshold = rule.value
        if isinstance(value, (str, bytes, bytearray, Sequence, Mapping)):
            if isinstance(threshold, (int, float)) and len(value) < threshold:
                return {
                    "loc": resolved_value.loc,
                    "msg": f"Field must have minimum size {threshold}.",
                    "type": "invalid",
                }
            return None
        if (
            isinstance(value, (int, float))
            and isinstance(threshold, (int, float))
            and value < threshold
        ):
            return {
                "loc": resolved_value.loc,
                "msg": f"Field must be at least {threshold}.",
                "type": "invalid",
            }
        return None
    if rule.kind == "max":
        threshold = rule.value
        if isinstance(value, (str, bytes, bytearray, Sequence, Mapping)):
            if isinstance(threshold, (int, float)) and len(value) > threshold:
                return {
                    "loc": resolved_value.loc,
                    "msg": f"Field must have maximum size {threshold}.",
                    "type": "invalid",
                }
            return None
        if (
            isinstance(value, (int, float))
            and isinstance(threshold, (int, float))
            and value > threshold
        ):
            return {
                "loc": resolved_value.loc,
                "msg": f"Field must be at most {threshold}.",
                "type": "invalid",
            }
        return None
    if rule.kind == "enum":
        enum_type = rule.value
        if not isinstance(enum_type, type) or not issubclass(enum_type, Enum):
            raise RequestValidationError(
                errors=(
                    {
                        "loc": resolved_value.loc,
                        "msg": "Enum rule must declare a valid Enum type.",
                        "type": "invalid",
                    },
                )
            )
        if isinstance(value, enum_type):
            return None
        valid_values = {member.value for member in enum_type}
        if value not in valid_values:
            return {
                "loc": resolved_value.loc,
                "msg": f"Field must be one of {sorted(valid_values)!r}.",
                "type": "invalid",
            }
        return None
    if rule.kind == "custom":
        handler = rule.handler
        if handler is None:
            raise RequestValidationError(
                errors=(
                    {
                        "loc": resolved_value.loc,
                        "msg": "Custom request rules require a handler.",
                        "type": "invalid",
                    },
                )
            )
        result = handler(
            RequestRuleContext(
                request=request,
                field=field,
                rule=rule,
                resolved_value=resolved_value,
                resolved_values=tuple(resolved_values),
            )
        )
        if result is None:
            return None
        if isinstance(result, str):
            return {
                "loc": resolved_value.loc,
                "msg": result,
                "type": "invalid",
            }
        return result
    raise RequestValidationError(
        errors=(
            {
                "loc": resolved_value.loc,
                "msg": f"Unsupported request rule '{rule.kind}'.",
                "type": "invalid",
            },
        )
    )


__all__ = [
    "ResolvedRuleValue",
    "field_loc",
    "resolve_rule_values",
    "split_field_path",
    "validate_request_rules",
]
