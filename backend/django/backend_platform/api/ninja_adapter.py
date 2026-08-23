from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ninja import Router
    from ninja.main import BoundRouter, NinjaAPI
    from ninja.router import PathView


def iter_child_router_registrations(
    router: Router,
) -> Iterable[tuple[str, Router, tuple[str, ...]]]:
    for prefix, child_router, tags in getattr(router, "_routers", ()):
        yield str(prefix), child_router, tuple(tags or ())


def top_level_router_registrations(api: NinjaAPI) -> Iterable[tuple[str, Router, tuple[Any, ...]]]:
    for registration in getattr(api, "_router_registrations", ()):
        prefix, router, *rest = registration
        yield str(prefix), router, tuple(rest)


def bound_routers(api: NinjaAPI) -> tuple[BoundRouter, ...]:
    return tuple(api._get_bound_routers())


def bound_router_path_operations(bound_router: BoundRouter) -> Iterable[tuple[str, PathView]]:
    yield from getattr(bound_router, "path_operations", {}).items()


def install_url_builder(api: NinjaAPI, builder: Callable[[NinjaAPI], list[object]]) -> None:
    api._get_urls = builder.__get__(api, api.__class__)
