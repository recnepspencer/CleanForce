"""Value-safe structural diagnostics for rejected HTTP inputs."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Literal, Protocol, cast

from django.http import HttpRequest, JsonResponse
from pydantic import BaseModel, RootModel


class ValidationErrorLike(Protocol):
    errors: list[dict[str, object]]


class RequestInputShape(RootModel[dict[str, str]]):
    pass


class RequestValidationIssue(BaseModel):
    path: str
    kind: str
    message: str


class RequestValidationProblem(BaseModel):
    detail: str
    code: Literal["request_validation_failed"] = "request_validation_failed"
    method: str
    path: str
    sent: dict[str, RequestInputShape]
    expected: dict[str, RequestInputShape]
    issues: tuple[RequestValidationIssue, ...]


def validation_error_response(
    request: HttpRequest,
    error: ValidationErrorLike | type[object],
) -> JsonResponse:
    errors = () if isinstance(error, type) else tuple(error.errors)
    problem = _ninja_validation_problem(request, errors)
    return JsonResponse(problem.model_dump(mode="json"), status=400)


def _ninja_validation_problem(
    request: HttpRequest,
    errors: tuple[dict[str, object], ...],
) -> RequestValidationProblem:
    locations = tuple(dict.fromkeys(_input_location(item) for item in errors))
    if not locations or locations == ("body",):
        return build_request_validation_problem(
            method=request.method or "",
            path=request_path_template(request),
            body=request.body,
            errors=errors,
        )
    sent: dict[str, dict[str, str]] = {}
    expected: dict[str, dict[str, str]] = {}
    issues: list[RequestValidationIssue] = []
    for location in locations:
        shape = request_location_shape(request, location)
        corrected = dict(shape)
        for item in errors:
            if _input_location(item) != location:
                continue
            corrected = _apply_correction(corrected, item) or {}
            issues.append(request_validation_issue(item, location=location))
        if shape:
            sent[location] = shape
        expected[location] = corrected
    return build_structural_validation_problem(
        method=request.method or "",
        path=request_path_template(request),
        sent=sent,
        expected=expected,
        issues=tuple(issues),
    )


def _input_location(error: dict[str, object]) -> str:
    raw = error.get("loc", ())
    location = (
        tuple(cast(tuple[object, ...] | list[object], raw))
        if isinstance(raw, (tuple, list))
        else ()
    )
    if not location:
        return "body"
    prefix = str(location[0])
    if prefix in {"body", "data", "payload"}:
        return "body"
    if prefix in {"form", "file", "files"}:
        return "multipart"
    return prefix if prefix in {"path", "query"} else "body"


def request_location_shape(request: HttpRequest, location: str) -> dict[str, str]:
    if location == "body":
        return _body_shape(request.body) or {}
    if location == "path":
        match = getattr(request, "resolver_match", None)
        values = getattr(match, "kwargs", {})
        return input_shape(dict(cast(Mapping[object, object], values)))
    if location == "query":
        values = {
            name: items[0] if len(items) == 1 else list(items)
            for name, items in request.GET.lists()
        }
        return input_shape(values)
    return multipart_shape(request)


def multipart_shape(request: HttpRequest) -> dict[str, str]:
    rendered: dict[str, str] = {}
    for name, values in request.POST.lists():
        rendered[name if len(values) == 1 else f"{name}[]"] = "string"
    for name, files in request.FILES.lists():
        rendered[name if len(files) == 1 else f"{name}[]"] = "file"
    return rendered


def build_request_validation_problem(
    *,
    method: str,
    path: str,
    body: bytes = b"",
    errors: tuple[dict[str, object], ...] = (),
    expected_body: dict[str, str] | None = None,
) -> RequestValidationProblem:
    sent_body = _body_shape(body)
    corrected = dict(sent_body) if sent_body is not None else None
    if expected_body is None:
        for item in errors:
            corrected = _apply_correction(corrected, item)
    return build_structural_validation_problem(
        method=method,
        path=path,
        sent={"body": sent_body} if sent_body is not None else {},
        expected=(
            {"body": expected_body}
            if expected_body is not None
            else ({"body": corrected} if corrected is not None else {})
        ),
        issues=tuple(request_validation_issue(item, location="body") for item in errors),
    )


def build_structural_validation_problem(
    *,
    method: str,
    path: str,
    sent: dict[str, dict[str, str]],
    expected: dict[str, dict[str, str]],
    issues: tuple[RequestValidationIssue, ...] = (),
) -> RequestValidationProblem:
    """Render one value-safe diff for any HTTP input location."""

    sent_shapes = {location: RequestInputShape(root=shape) for location, shape in sent.items()}
    expected_shapes = {
        location: RequestInputShape(root=shape) for location, shape in expected.items()
    }
    normalized_method = method.upper()
    return RequestValidationProblem(
        detail=_render_contract_diff(
            method=normalized_method,
            path=path,
            sent=sent_shapes,
            expected=expected_shapes,
        ),
        method=normalized_method,
        path=path,
        sent=sent_shapes,
        expected=expected_shapes,
        issues=issues,
    )


def _render_contract_diff(
    *,
    method: str,
    path: str,
    sent: dict[str, RequestInputShape],
    expected: dict[str, RequestInputShape],
) -> str:
    sections = [f"{method} {path}"]
    locations = dict.fromkeys((*sent, *expected))
    for location in locations:
        sent_shape = sent.get(location)
        expected_shape = expected.get(location)
        if sent_shape is not None:
            sections.append(
                f"Sent {location}:\n" + json.dumps(sent_shape.root, indent=2, ensure_ascii=False)
            )
        if expected_shape is not None:
            sections.append(
                f"Expected {location}:\n"
                + json.dumps(expected_shape.root, indent=2, ensure_ascii=False)
            )
    return "\n\n".join(sections)


def input_shape(value: object) -> dict[str, str]:
    """Describe input structure without retaining any submitted value."""

    rendered: dict[str, str] = {}
    _flatten_value(value, rendered)
    return rendered


def contract_shape(contract: type[BaseModel]) -> dict[str, str]:
    schema = contract.model_json_schema()
    rendered: dict[str, str] = {}
    _flatten_schema(schema, schema, rendered)
    return rendered


def request_path_template(request: HttpRequest) -> str:
    match = getattr(request, "resolver_match", None)
    route = getattr(match, "route", None)
    if not isinstance(route, str) or not route:
        return request.path
    public = re.sub(r"<(?:(?:[^:>]+):)?([^>]+)>", r"{\1}", route)
    return "/" + public.lstrip("/")


def _body_shape(body: bytes) -> dict[str, str] | None:
    if not body:
        return None
    try:
        return input_shape(json.loads(body.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"$": "invalid_json"}


def _flatten_value(
    value: object,
    rendered: dict[str, str],
    path: tuple[str, ...] = (),
) -> None:
    key = ".".join(path) or "$"
    if isinstance(value, dict):
        mapping = cast(dict[object, object], value)
        if not mapping:
            rendered[key] = "object"
        for name, item in mapping.items():
            _flatten_value(item, rendered, (*path, str(name)))
        return
    if isinstance(value, list):
        items = cast(list[object], value)
        if not items:
            rendered[f"{key}[]"] = "unknown"
        for item in items:
            _flatten_value(item, rendered, (*path[:-1], f"{path[-1]}[]") if path else ("$[]",))
        return
    rendered[key] = _scalar_kind(value)


def _scalar_kind(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    return "unknown"


def request_validation_issue(error: dict[str, object], *, location: str) -> RequestValidationIssue:
    field_path = _error_location(error)
    return RequestValidationIssue(
        path=".".join((location, *(str(item) for item in field_path))),
        kind=str(error.get("type", "validation_error")),
        message=str(error.get("msg", "Input does not satisfy its contract.")),
    )


def _error_location(error: dict[str, object]) -> list[object]:
    raw = error.get("loc", ())
    location = (
        list(cast(tuple[object, ...] | list[object], raw)) if isinstance(raw, (tuple, list)) else []
    )
    while location and location[0] in {
        "body",
        "data",
        "payload",
        "path",
        "query",
        "form",
        "file",
        "files",
    }:
        location.pop(0)
    return location


def _apply_correction(
    shape: dict[str, str] | None,
    error: dict[str, object],
) -> dict[str, str] | None:
    if shape is None:
        shape = {}
    location = _error_location(error)
    if not location:
        return shape
    key = ".".join(str(item) for item in location)
    if error.get("type") == "extra_forbidden":
        for found in tuple(shape):
            if found == key or found.startswith(f"{key}.") or found.startswith(f"{key}[]"):
                shape.pop(found)
        return shape
    replacement = "required" if error.get("type") == "missing" else str(error.get("msg", "invalid"))
    shape[key] = replacement
    return shape


def _flatten_schema(
    schema: dict[str, object],
    root: dict[str, object],
    rendered: dict[str, str],
    path: tuple[str, ...] = (),
) -> None:
    reference = schema.get("$ref")
    if isinstance(reference, str) and reference.startswith("#/$defs/"):
        definitions = root.get("$defs", {})
        target = (
            cast(dict[object, object], definitions).get(reference.removeprefix("#/$defs/"))
            if isinstance(definitions, dict)
            else None
        )
        if isinstance(target, dict):
            _flatten_schema(cast(dict[str, object], target), root, rendered, path)
            return
    alternatives = schema.get("anyOf") or schema.get("oneOf")
    if isinstance(alternatives, list):
        key = ".".join(path) or "$"
        rendered[key] = " | ".join(
            _schema_kind(cast(dict[str, object], item), root)
            for item in cast(list[object], alternatives)
            if isinstance(item, dict)
        )
        return
    properties = schema.get("properties")
    if isinstance(properties, dict):
        for name, value in cast(dict[object, object], properties).items():
            if isinstance(value, dict):
                _flatten_schema(cast(dict[str, object], value), root, rendered, (*path, str(name)))
        return
    if schema.get("type") == "array" and isinstance(schema.get("items"), dict):
        array_path = (*path[:-1], f"{path[-1]}[]") if path else ("$[]",)
        _flatten_schema(cast(dict[str, object], schema["items"]), root, rendered, array_path)
        return
    rendered[".".join(path) or "$"] = _schema_kind(schema, root)


def _schema_kind(schema: dict[str, object], root: dict[str, object]) -> str:
    reference = schema.get("$ref")
    if isinstance(reference, str) and reference.startswith("#/$defs/"):
        definitions = root.get("$defs", {})
        target = (
            cast(dict[object, object], definitions).get(reference.removeprefix("#/$defs/"))
            if isinstance(definitions, dict)
            else None
        )
        if isinstance(target, dict):
            return _schema_kind(cast(dict[str, object], target), root)
    kind = schema.get("type")
    return str(kind) if isinstance(kind, str) else "unknown"


__all__ = [
    "RequestValidationIssue",
    "RequestValidationProblem",
    "RequestInputShape",
    "build_request_validation_problem",
    "build_structural_validation_problem",
    "contract_shape",
    "input_shape",
    "multipart_shape",
    "request_path_template",
    "request_location_shape",
    "request_validation_issue",
    "validation_error_response",
]
