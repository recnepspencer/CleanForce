"""Route definitions, normalization, and conflict classification."""

from __future__ import annotations

from dataclasses import dataclass
from functools import total_ordering
from typing import Literal

HttpMethod = Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
RouteConflictKind = Literal["duplicate", "ambiguous", "shadowed", "same_shape_dynamic"]


@dataclass(frozen=True, slots=True)
class RouteSegment:
    raw: str
    kind: Literal["static", "dynamic"]
    converter: str | None = None
    parameter_name: str | None = None

    @property
    def shape_token(self) -> str:
        if self.kind == "static":
            return self.raw
        if self.converter:
            return f"{{{self.converter}}}"
        return "{}"

    @property
    def specificity_rank(self) -> tuple[int, str]:
        if self.kind == "static":
            return (0, self.raw)
        if self.converter is not None:
            return (1, self.converter)
        return (2, "")


@total_ordering
@dataclass(frozen=True, slots=True)
class RouteDefinition:
    method: HttpMethod
    path: str
    file_path: str
    line_number: int
    segments: tuple[RouteSegment, ...]

    @property
    def specificity_score(self) -> tuple[object, ...]:
        return (
            -len(self.segments),
            tuple(segment.specificity_rank for segment in self.segments),
            self.path,
            self.method,
        )

    @property
    def structural_shape(self) -> tuple[str, ...]:
        return tuple(segment.shape_token for segment in self.segments)

    @property
    def has_dynamic_segments(self) -> bool:
        return any(segment.kind == "dynamic" for segment in self.segments)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, RouteDefinition):
            return NotImplemented
        return self.specificity_score < other.specificity_score


@dataclass(frozen=True, slots=True)
class RouteConflict:
    left: RouteDefinition
    right: RouteDefinition
    kind: RouteConflictKind


def build_route_definition(
    *,
    method: HttpMethod,
    path: str,
    file_path: str,
    line_number: int,
) -> RouteDefinition:
    normalized_path = normalize_route_path(path)
    return RouteDefinition(
        method=method,
        path=normalized_path,
        file_path=file_path,
        line_number=line_number,
        segments=parse_route_segments(normalized_path),
    )


def normalize_route_path(path: str) -> str:
    stripped = path.strip()
    if not stripped.startswith("/"):
        stripped = f"/{stripped}"
    if stripped != "/" and stripped.endswith("/"):
        stripped = stripped[:-1]
    return stripped


def parse_route_segments(path: str) -> tuple[RouteSegment, ...]:
    if path == "/":
        return ()
    segments: list[RouteSegment] = []
    for raw_segment in path.strip("/").split("/"):
        if raw_segment.startswith("{") and raw_segment.endswith("}"):
            inner = raw_segment[1:-1]
            converter: str | None = None
            parameter_name = inner
            if ":" in inner:
                converter, parameter_name = inner.split(":", 1)
                converter = _canonicalize_converter_name(converter)
            segments.append(
                RouteSegment(
                    raw=raw_segment,
                    kind="dynamic",
                    converter=converter,
                    parameter_name=parameter_name,
                )
            )
            continue
        segments.append(RouteSegment(raw=raw_segment, kind="static"))
    return tuple(segments)


def _canonicalize_converter_name(converter: str) -> str:
    if converter == "uuid":
        return "uuidstr"
    return converter


def detect_route_conflicts(routes: tuple[RouteDefinition, ...]) -> tuple[RouteConflict, ...]:
    conflicts: list[RouteConflict] = []
    for index, left in enumerate(routes):
        for right in routes[index + 1 :]:
            conflict_kind = classify_route_conflict(left, right)
            if conflict_kind is None:
                continue
            conflicts.append(RouteConflict(left=left, right=right, kind=conflict_kind))
    return tuple(conflicts)


def classify_route_conflict(
    left: RouteDefinition,
    right: RouteDefinition,
) -> RouteConflictKind | None:
    if left.path == right.path:
        if left.method == right.method:
            return "duplicate"
        return None
    if _is_same_shape_dynamic_ambiguity(left, right):
        return "same_shape_dynamic"
    if _routes_overlap(left, right):
        return "shadowed"
    return None


def _routes_overlap(left: RouteDefinition, right: RouteDefinition) -> bool:
    if len(left.segments) != len(right.segments):
        return False
    for left_segment, right_segment in zip(left.segments, right.segments, strict=True):
        if not _segments_overlap(left_segment, right_segment):
            return False
    return True


def _is_same_shape_dynamic_ambiguity(left: RouteDefinition, right: RouteDefinition) -> bool:
    if len(left.segments) != len(right.segments):
        return False
    if not left.has_dynamic_segments or not right.has_dynamic_segments:
        return False
    if left.structural_shape != right.structural_shape:
        return False
    return left.path != right.path


def _segments_overlap(left: RouteSegment, right: RouteSegment) -> bool:
    if left.kind == "static" and right.kind == "static":
        return left.raw == right.raw
    if left.kind == "dynamic" and right.kind == "dynamic":
        return _dynamic_segments_overlap(left, right)
    dynamic_segment = left if left.kind == "dynamic" else right
    static_segment = right if left.kind == "dynamic" else left
    return _dynamic_matches_static(dynamic_segment, static_segment.raw)


def _dynamic_segments_overlap(left: RouteSegment, right: RouteSegment) -> bool:
    if left.converter is None or right.converter is None:
        return True
    return left.converter == right.converter


def _dynamic_matches_static(dynamic: RouteSegment, static_value: str) -> bool:
    converter = dynamic.converter
    if converter is None:
        return True
    if converter == "int":
        return static_value.isdigit()
    if converter in {"uuid", "uuidstr"}:
        parts = static_value.split("-")
        lengths = (8, 4, 4, 4, 12)
        if len(parts) != 5:
            return False
        return all(
            len(part) == length and all(ch in "0123456789abcdefABCDEF" for ch in part)
            for part, length in zip(parts, lengths, strict=True)
        )
    return True


def join_route_paths(prefix: str, path: str) -> str:
    prefix_value = prefix.strip()
    path_value = path.strip()
    if not prefix_value:
        return normalize_route_path(path_value or "/")
    if not path_value:
        return normalize_route_path(prefix_value)
    return normalize_route_path(f"{prefix_value.rstrip('/')}/{path_value.lstrip('/')}")


__all__ = [
    "HttpMethod",
    "RouteConflict",
    "RouteConflictKind",
    "RouteDefinition",
    "RouteSegment",
    "build_route_definition",
    "classify_route_conflict",
    "detect_route_conflicts",
    "join_route_paths",
    "normalize_route_path",
    "parse_route_segments",
]
