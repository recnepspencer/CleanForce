"""Public typed-request routing facade."""

from backend_platform.api.request_actions import (
    request_collection_action,
    request_form_action,
    request_resource_action,
)
from backend_platform.api.request_binding import (
    route_form_request_resource,
    route_query_request_collection,
    route_query_request_resource,
    route_request_collection,
    route_request_resource,
)
from backend_platform.api.request_endpoints import (
    RequestEndpointContract,
    define_form_request_endpoint,
    define_request_collection_endpoint,
    define_request_resource_endpoint,
    request_collection_endpoint,
    request_resource_endpoint,
)

__all__ = [
    "RequestEndpointContract",
    "define_form_request_endpoint",
    "define_request_collection_endpoint",
    "define_request_resource_endpoint",
    "request_collection_action",
    "request_collection_endpoint",
    "request_form_action",
    "request_resource_action",
    "request_resource_endpoint",
    "route_request_collection",
    "route_request_resource",
    "route_form_request_resource",
    "route_query_request_collection",
    "route_query_request_resource",
]
