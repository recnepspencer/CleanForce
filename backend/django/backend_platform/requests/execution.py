from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TypeVar, get_args, get_origin

from django.http import HttpRequest
from pydantic import ValidationError

from backend_platform.declaration_errors import PlatformDeclarationError
from backend_platform.requests.authorization import authorize_request
from backend_platform.requests.binding import build_request_binding
from backend_platform.requests.contracts import RequestContract
from backend_platform.requests.errors import RequestValidationError
from backend_platform.requests.preparation import apply_request_preparation
from backend_platform.requests.rules import validate_request_rules
from backend_platform.requests.validation import construct_request, instantiate_request

IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")
QueryT = TypeVar("QueryT")
PayloadT = TypeVar("PayloadT")
RequestT = TypeVar("RequestT", bound=RequestContract)


def build_request(
    request_type: type[RequestT],
    request: HttpRequest,
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    path: PathT | None = None,
    route_params: Mapping[str, str] | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> RequestT:
    _assert_valid_request_declaration(request_type)
    if path is not None and route_params is not None:
        raise PlatformDeclarationError(
            "Request construction may not provide both path and route_params.",
            code="ambiguous_request_path_input",
            detail={"request_type": request_type.__name__},
        )
    path_binding = request_type.declared_path_binding()
    if route_params is not None and path_binding is None:
        raise PlatformDeclarationError(
            "route_params were provided for a request that does not declare path_binding.",
            code="unexpected_route_params",
            detail={"request_type": request_type.__name__},
        )
    resolved_identity_resolver = identity_resolver or request_type.declared_identity_resolver()
    identity = (
        resolved_identity_resolver(request) if resolved_identity_resolver is not None else None
    )
    if path is None and route_params is not None and path_binding is not None:
        resolver = getattr(path_binding, "resolver", None)
        if not callable(resolver):
            raise PlatformDeclarationError(
                "Request path_binding does not expose a route resolver.",
                code="request_path_binding_resolver_missing",
            )
        path = resolver(path_binding, request, route_params)
    binding = build_request_binding(
        request,
        identity=identity,
        path=path,
        query=query,
        payload=payload,
    )
    request_object = construct_request(request_type, binding=binding)
    binding = apply_request_preparation(
        binding,
        request_object.prepare_for_validation(),
    )
    query = _coerce_query_input(
        request_type,
        request,
        query=binding.query,
    )
    payload = _coerce_payload_input(
        request_type,
        payload=binding.payload,
    )
    binding = build_request_binding(
        request,
        identity=identity,
        path=path,
        query=query,
        payload=payload,
    )
    binding_errors = request_type.validate_binding_state(binding)
    if binding_errors:
        raise RequestValidationError(errors=binding_errors)
    request_object = instantiate_request(request_type, binding=binding)
    rule_errors = validate_request_rules(request_object, request_object.rules())
    if rule_errors:
        raise RequestValidationError(errors=rule_errors)
    after_validation_errors = request_object.after_validation()
    if after_validation_errors:
        raise RequestValidationError(errors=after_validation_errors)
    request_errors = request_object.validate_request()
    if request_errors:
        raise RequestValidationError(errors=request_errors)
    return authorize_request(request_object)


def normalize_request(request_object: RequestT) -> object:
    return request_object.normalized()


def _coerce_query_input(
    request_type: type[RequestT],
    request: HttpRequest,
    *,
    query: object | None,
) -> object | None:
    query_type = request_type.declared_query_type()
    if query_type is None:
        return query
    raw_query = query if query is not None else _raw_query_mapping(request, query_type)
    if raw_query is None:
        return None
    if isinstance(raw_query, query_type):
        return raw_query
    try:
        return query_type.model_validate(raw_query, strict=False)
    except ValidationError as exc:
        raise RequestValidationError(errors=tuple(exc.errors(include_url=False))) from exc


def _coerce_payload_input(
    request_type: type[RequestT],
    *,
    payload: object | None,
) -> object | None:
    payload_type = request_type.declared_payload_type()
    if payload_type is None or payload is None:
        return payload
    if isinstance(payload, payload_type):
        return payload
    try:
        raw_payload, injected_fields = _payload_mapping_with_nullable_optionals(
            payload_type, payload
        )
        validated = payload_type.model_validate(raw_payload, strict=False)
        if injected_fields:
            fields_set = set(getattr(validated, "__pydantic_fields_set__", set()))
            fields_set.difference_update(injected_fields)
            object.__setattr__(validated, "__pydantic_fields_set__", fields_set)
        return validated
    except ValidationError as exc:
        raise RequestValidationError(errors=tuple(exc.errors(include_url=False))) from exc


def _payload_mapping_with_nullable_optionals(
    payload_type: type[object],
    payload: object,
) -> tuple[object, tuple[str, ...]]:
    model_fields = getattr(payload_type, "model_fields", None)
    if not isinstance(model_fields, dict) or not isinstance(payload, Mapping):
        return payload, ()
    normalized = dict(payload)
    injected_fields: list[str] = []
    for field_name, field_info in model_fields.items():
        if field_name in normalized:
            continue
        if not field_info.is_required():
            continue
        annotation = getattr(field_info, "annotation", None)
        if _annotation_accepts_none(annotation):
            normalized[field_name] = None
            injected_fields.append(field_name)
    return normalized, tuple(injected_fields)


def _annotation_accepts_none(annotation: object) -> bool:
    if annotation is None:
        return False
    if annotation is type(None):
        return True
    origin = get_origin(annotation)
    if origin is None:
        return False
    return any(_annotation_accepts_none(argument) for argument in get_args(annotation))


def _raw_query_mapping(
    request: HttpRequest,
    query_type: type[object],
) -> dict[str, object] | None:
    model_fields = getattr(query_type, "model_fields", None)
    if not isinstance(model_fields, dict):
        return None
    raw_querydict = request.GET
    if not raw_querydict:
        return None
    resolved: dict[str, object] = {}
    for field_name, field in model_fields.items():
        if field_name not in raw_querydict:
            continue
        annotation = getattr(field, "annotation", None)
        if _annotation_accepts_many(annotation):
            resolved[field_name] = raw_querydict.getlist(field_name)
            continue
        resolved[field_name] = raw_querydict.get(field_name)
    return resolved


def _annotation_accepts_many(annotation: object) -> bool:
    from typing import get_args, get_origin

    origin = get_origin(annotation)
    if origin in {list, tuple, set, frozenset}:
        return True
    return any(_annotation_accepts_many(arg) for arg in get_args(annotation))


def _assert_valid_request_declaration(request_type: type[RequestT]) -> None:
    declaration_errors = request_type.validate_declaration()
    if declaration_errors:
        raise PlatformDeclarationError(
            "Request declaration is invalid.",
            code="invalid_request_declaration",
            detail={
                "request_type": request_type.__name__,
                "errors": declaration_errors,
            },
        )
    path_binding = request_type.declared_path_binding()
    if path_binding is not None and not _is_route_path_binding(path_binding):
        raise PlatformDeclarationError(
            "Request path_binding must be declared with route_path_binding(...).",
            code="invalid_request_path_binding",
            detail={"request_type": request_type.__name__},
        )
    if path_binding is not None and not request_type.requires_path:
        raise PlatformDeclarationError(
            "Request path_binding requires requires_path=True.",
            code="request_path_binding_requires_path",
            detail={"request_type": request_type.__name__},
        )


def _is_route_path_binding(value: object) -> bool:
    return hasattr(value, "steps") and hasattr(value, "builder")


__all__ = [
    "build_request",
    "normalize_request",
]
