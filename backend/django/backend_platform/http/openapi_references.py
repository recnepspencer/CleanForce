"""Self-contained OpenAPI operations for runtime installers."""

from __future__ import annotations

from typing import TypeGuard, cast


def resolved_openapi_operation(
    document: dict[str, object], method: str, path: str
) -> dict[str, object]:
    """Resolve local component references for one operation."""

    raw_paths = document.get("paths", {})
    paths = cast(dict[str, object], raw_paths) if isinstance(raw_paths, dict) else {}
    raw_path_item = paths.get(path, {})
    path_item = cast(dict[str, object], raw_path_item) if isinstance(raw_path_item, dict) else {}
    raw_operation = path_item.get(method.lower())
    if not isinstance(raw_operation, dict):
        raise ValueError(f"OpenAPI operation is missing: {method} {path}")
    resolved = _resolve(cast(dict[str, object], raw_operation), document, ())
    if not isinstance(resolved, dict):
        raise ValueError(f"OpenAPI operation did not resolve to an object: {method} {path}")
    return cast(dict[str, object], resolved)


def _resolve(value: object, document: dict[str, object], stack: tuple[str, ...]) -> object:
    if isinstance(value, list):
        return [_resolve(item, document, stack) for item in cast(list[object], value)]
    if not isinstance(value, dict):
        return value
    mapping = cast(dict[str, object], value)
    reference = mapping.get("$ref")
    if isinstance(reference, str) and reference.startswith("#/"):
        if reference in stack:
            return {"$ref": reference}
        target: object = document
        for segment in reference[2:].split("/"):
            if not _is_object_mapping(target):
                raise ValueError(
                    f"OpenAPI reference does not resolve through an object: {reference}"
                )
            target = target[segment]
        resolved = _resolve(target, document, (*stack, reference))
        siblings = {
            key: _resolve(item, document, stack) for key, item in mapping.items() if key != "$ref"
        }
        if isinstance(resolved, dict):
            return {**cast(dict[object, object], resolved), **siblings}
        return resolved
    return {key: _resolve(item, document, stack) for key, item in mapping.items()}


def _is_object_mapping(value: object) -> TypeGuard[dict[str, object]]:
    if not isinstance(value, dict):
        return False
    mapping = cast(dict[object, object], value)
    return all(isinstance(key, str) for key in mapping)


__all__ = ["resolved_openapi_operation"]
