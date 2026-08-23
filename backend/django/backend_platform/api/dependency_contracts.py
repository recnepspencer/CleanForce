"""Dependency declaration contracts and annotation classification."""

from __future__ import annotations

import inspect
from enum import StrEnum
from typing import Any, ForwardRef, get_origin

from backend_platform.contracts import StrictContract


class DependencyLifecycle(StrEnum):
    TRANSIENT = "transient"
    SINGLETON = "singleton"


class InjectableAnnotationKind(StrEnum):
    MISSING = "missing"
    TYPE = "type"
    ANY = "any"
    FORWARD_REF = "forward_ref"
    UNKNOWN = "unknown"


class DependencyRegistration(StrictContract):
    type_name: str
    lifecycle: DependencyLifecycle
    source: str


class InjectableParameterContract(StrictContract):
    name: str
    annotation_kind: InjectableAnnotationKind
    annotation_name: str | None = None
    has_default: bool


class InjectableDeclarationContract(StrictContract):
    type_name: str
    injectable: bool
    lifecycle: DependencyLifecycle
    parameters: tuple[InjectableParameterContract, ...] = ()


def describe_annotation(
    *,
    raw_annotation: object,
    resolved_annotation: object,
) -> tuple[InjectableAnnotationKind, str | None]:
    if raw_annotation is inspect.Signature.empty:
        return InjectableAnnotationKind.MISSING, None
    if resolved_annotation is Any or raw_annotation is Any:
        return InjectableAnnotationKind.ANY, "Any"
    if isinstance(resolved_annotation, type):
        return InjectableAnnotationKind.TYPE, resolved_annotation.__name__
    if isinstance(raw_annotation, str):
        annotation_name = raw_annotation.strip("'")
        if annotation_name == "Any":
            return InjectableAnnotationKind.ANY, "Any"
        return InjectableAnnotationKind.FORWARD_REF, annotation_name
    if isinstance(raw_annotation, ForwardRef):
        return InjectableAnnotationKind.FORWARD_REF, str(raw_annotation.__forward_arg__)
    if isinstance(raw_annotation, type):
        return InjectableAnnotationKind.TYPE, raw_annotation.__name__
    origin = get_origin(resolved_annotation)
    if isinstance(origin, type):
        return InjectableAnnotationKind.TYPE, origin.__name__
    return InjectableAnnotationKind.UNKNOWN, getattr(raw_annotation, "__name__", None)


__all__ = [
    "DependencyLifecycle",
    "DependencyRegistration",
    "InjectableAnnotationKind",
    "InjectableDeclarationContract",
    "InjectableParameterContract",
    "describe_annotation",
]
