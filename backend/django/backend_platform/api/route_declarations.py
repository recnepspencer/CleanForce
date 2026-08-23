"""Declare routes and compile router-local declarations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from django.conf import settings

from backend_platform.api.controllers import ControllerActionDescriptor
from backend_platform.api.ninja_adapter import iter_child_router_registrations
from backend_platform.api.route_definitions import (
    HttpMethod,
    RouteDefinition,
    build_route_definition,
    join_route_paths,
    normalize_route_path,
)

if TYPE_CHECKING:
    from ninja import Router

_DECLARATIONS_ATTR = "__platform_route_declarations__"
_COMPILED_COUNT_ATTR = "__platform_compiled_route_count__"


@dataclass(frozen=True, slots=True)
class RouteDeclaration:
    method: HttpMethod
    raw_path: str
    normalized_path: str
    controller: ControllerActionDescriptor[Any] | Any
    response_contract: object | None
    status_policy: str
    source_file: str
    source_line: int
    router_identity: str

    @property
    def definition(self) -> RouteDefinition:
        return build_route_definition(
            method=self.method,
            path=self.normalized_path,
            file_path=self.source_file,
            line_number=self.source_line,
        )


def declare_route(
    router: Router,
    *,
    method: HttpMethod,
    path: str,
    controller: ControllerActionDescriptor[Any] | Any,
    response_contract: object | None,
    status_policy: str,
    source_file: str,
    source_line: int,
) -> RouteDeclaration:
    declaration = RouteDeclaration(
        method=method.upper(),  # type: ignore[arg-type]
        raw_path=path,
        normalized_path=normalize_route_path(path),
        controller=controller,
        response_contract=response_contract,
        status_policy=status_policy,
        source_file=source_file,
        source_line=source_line,
        router_identity=_router_identity(router),
    )
    declarations = list(getattr(router, _DECLARATIONS_ATTR, ()))
    declarations.append(declaration)
    setattr(router, _DECLARATIONS_ATTR, tuple(declarations))
    if getattr(settings, "PLATFORM_DIRECT_HTTP_ROUTING", True):
        router.add_api_operation(
            path,
            [method.upper()],
            _router_callable_for_declaration(declaration),
            response=response_contract,
        )
    return declaration


def declared_routes(router: Router) -> tuple[RouteDeclaration, ...]:
    return tuple(getattr(router, _DECLARATIONS_ATTR, ()))


def collect_declared_routes(
    router: Router, *, _seen: set[int] | None = None
) -> tuple[RouteDeclaration, ...]:
    seen = set() if _seen is None else _seen
    router_id = id(router)
    if router_id in seen:
        return ()
    seen.add(router_id)
    declarations = list(declared_routes(router))
    for _prefix, child_router, _tags in iter_child_router_registrations(router):
        declarations.extend(collect_declared_routes(child_router, _seen=seen))
    return tuple(declarations)


def collect_declared_routes_with_prefix(
    router: Router,
    *,
    prefix: str = "",
    _seen: set[tuple[int, str]] | None = None,
) -> tuple[RouteDeclaration, ...]:
    seen = set() if _seen is None else _seen
    seen_key = (id(router), normalize_route_path(prefix or "/"))
    if seen_key in seen:
        return ()
    seen.add(seen_key)
    declarations: list[RouteDeclaration] = []
    for declaration in declared_routes(router):
        full_path = join_route_paths(prefix, declaration.normalized_path)
        declarations.append(
            RouteDeclaration(
                method=declaration.method,
                raw_path=declaration.raw_path,
                normalized_path=full_path,
                controller=declaration.controller,
                response_contract=declaration.response_contract,
                status_policy=declaration.status_policy,
                source_file=declaration.source_file,
                source_line=declaration.source_line,
                router_identity=declaration.router_identity,
            )
        )
    for child_prefix, child_router, _tags in iter_child_router_registrations(router):
        child_full_prefix = join_route_paths(prefix, child_prefix)
        declarations.extend(
            collect_declared_routes_with_prefix(
                child_router,
                prefix=child_full_prefix,
                _seen=seen,
            )
        )
    return tuple(declarations)


def compile_router_declarations(router: Router) -> None:
    declarations = declared_routes(router)
    compiled_count = int(getattr(router, _COMPILED_COUNT_ATTR, 0))
    if compiled_count >= len(declarations):
        return

    for declaration in sorted(
        declarations[compiled_count:],
        key=lambda item: item.definition.specificity_score,
    ):
        endpoint_callable = _router_callable_for_declaration(declaration)
        if declaration.response_contract is None:
            getattr(router, declaration.method.lower())(declaration.normalized_path)(
                endpoint_callable
            )
            continue
        getattr(router, declaration.method.lower())(
            declaration.normalized_path,
            response=declaration.response_contract,
        )(endpoint_callable)
    setattr(router, _COMPILED_COUNT_ATTR, len(declarations))


def compile_router_tree(router: Router, *, _seen: set[int] | None = None) -> None:
    seen = set() if _seen is None else _seen
    router_id = id(router)
    if router_id in seen:
        return
    seen.add(router_id)
    compile_router_declarations(router)
    for _prefix, child_router, _tags in iter_child_router_registrations(router):
        compile_router_tree(child_router, _seen=seen)


def _router_identity(router: Router) -> str:
    return f"{router.__class__.__module__}.{router.__class__.__qualname__}:{id(router)}"


def _router_callable_for_declaration(declaration: RouteDeclaration) -> Any:
    controller = declaration.controller
    if isinstance(controller, ControllerActionDescriptor):
        cached = getattr(controller, "__platform_route_callable__", None)
        if cached is not None:
            return cached

        def route_callable(*args: object, **kwargs: object) -> Any:
            return controller(*args, **kwargs)

        route_callable.__name__ = controller.__name__
        route_callable.__qualname__ = controller.__qualname__
        route_callable.__module__ = controller.__module__
        route_callable.__doc__ = controller.__doc__
        route_callable.__signature__ = controller.__signature__
        route_callable.__annotations__ = getattr(controller, "__annotations__", {})
        route_callable.__wrapped__ = controller.__controller_action__
        controller.__platform_route_callable__ = route_callable
        return route_callable
    return controller


__all__ = [
    "RouteDeclaration",
    "collect_declared_routes",
    "collect_declared_routes_with_prefix",
    "compile_router_declarations",
    "compile_router_tree",
    "declare_route",
    "declared_routes",
]
