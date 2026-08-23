"""Register the CleanForce platform's Django system checks."""

# Importing these modules registers their direct checks with Django. The
# declaration checks below are re-exported from this canonical registry.
import backend_platform.authorization.policy.checks as _access_checks  # noqa: F401
from backend_platform.checking.declarations import (
    check_platform_provider_declarations,
    check_request_contract_declarations,
    check_resource_contract_declarations,
)
from backend_platform.checking.dependencies import (
    check_controller_action_declarations,
    check_injectable_declarations,
)
from backend_platform.checking.route_checks import (
    check_compiled_route_graph,
    check_request_endpoint_declarations,
    check_root_url_bootstrap,
    check_route_declaration_collisions,
    check_route_module_bootstrap,
)
from backend_platform.checking.static_usage import (
    check_direct_route_registration_usage,
    check_manual_request_construction_usage,
)

__all__ = [
    "check_compiled_route_graph",
    "check_controller_action_declarations",
    "check_direct_route_registration_usage",
    "check_injectable_declarations",
    "check_manual_request_construction_usage",
    "check_platform_provider_declarations",
    "check_request_contract_declarations",
    "check_request_endpoint_declarations",
    "check_resource_contract_declarations",
    "check_root_url_bootstrap",
    "check_route_declaration_collisions",
    "check_route_module_bootstrap",
]
