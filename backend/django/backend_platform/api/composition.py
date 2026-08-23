"""Consumer-owned API composition helpers."""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
from types import ModuleType

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from ninja import NinjaAPI

from backend_platform.api.constants import API_TITLE, API_VERSION
from backend_platform.api.endpoints import define_http_endpoint
from backend_platform.api.ninja_runtime import create_api as _create_api
from backend_platform.api.response_artifacts import resource_response
from backend_platform.api.route_graph import RouteGraphProjection, route_graph_projection
from backend_platform.api.transport import render_resource_response, response_contract
from backend_platform.authorization.runtime import read_recorded_boundary_decisions

RouteGraphAuthorizer = Callable[[HttpRequest], None]


def create_api(*, title: str = API_TITLE, version: str = API_VERSION) -> NinjaAPI:
    """Create an API that the consuming project's URL module owns."""

    return _create_api(title=title, version=version)


def configured_urlconf() -> ModuleType:
    """Load the consuming project's configured URL module."""

    module_name = getattr(settings, "ROOT_URLCONF", None)
    if not isinstance(module_name, str) or not module_name:
        raise ImproperlyConfigured("ROOT_URLCONF must name the consuming project's URL module")
    return import_module(module_name)


def configured_api() -> NinjaAPI:
    """Resolve the API composed by the consuming project."""

    module = configured_urlconf()
    api = getattr(module, "api", None)
    if not isinstance(api, NinjaAPI):
        raise ImproperlyConfigured(f"{module.__name__} must expose a NinjaAPI instance named 'api'")
    return api


def register_route_graph_endpoint(
    api: NinjaAPI,
    *,
    authorize: RouteGraphAuthorizer,
) -> None:
    """Register the platform route graph through the consumer-owned API root."""

    def get_route_graph(request: HttpRequest) -> RouteGraphProjection:
        authorize(request)
        return render_resource_response(
            resource_response(
                route_graph_projection(
                    api,
                    boundary_decisions=read_recorded_boundary_decisions(request),
                ),
                resource_key="backend_platform.route_graph",
            )
        )

    define_http_endpoint(
        api,
        method="get",
        path="/platform/route-graph",
        endpoint=get_route_graph,
        response=response_contract(RouteGraphProjection),
    )


__all__ = [
    "configured_api",
    "configured_urlconf",
    "create_api",
    "register_route_graph_endpoint",
    "RouteGraphAuthorizer",
]
