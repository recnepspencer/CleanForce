from __future__ import annotations

from importlib import import_module

_MODULE_EXPORTS: dict[str, tuple[str, ...]] = {
    "backend_platform.api.errors": (
        "ApiClientError",
        "BadRequestError",
        "ConflictError",
        "DomainClientError",
        "DomainInvariantError",
        "ForbiddenError",
        "NotFoundError",
        "PlatformConfigurationError",
        "PlatformDeclarationError",
        "PlatformRegistrationError",
        "PreconditionFailedError",
        "ServiceUnavailableError",
        "UnauthorizedError",
        "bad_request",
        "conflict",
        "forbidden",
        "invariant_error",
        "not_found",
        "precondition_failed",
        "service_unavailable",
        "unauthorized",
    ),
    "backend_platform.api.ninja_runtime": ("create_api",),
    "backend_platform.api.composition": ("register_route_graph_endpoint",),
    "backend_platform.api.manifests": (
        "RouteManifestView",
        "route_manifest",
        "route_manifest_view",
    ),
    "backend_platform.api.route_graph": (
        "RouteGraphConflictProjection",
        "RouteGraphConflictSideProjection",
        "RouteGraphHandlerProjection",
        "RouteGraphOperationProjection",
        "RouteGraphProjection",
        "RouteGraphSourceProjection",
        "RouteGraphSummaryProjection",
        "RouteGraphTagProjection",
        "route_graph_projection",
    ),
    "backend_platform.api.endpoints": (
        "EndpointStatusPolicy",
        "controller_response_contract",
        "define_http_endpoint",
        "define_resource_endpoint",
    ),
    "backend_platform.api.proof_inputs": (
        "build_identity_context",
        "build_path_context",
    ),
    "backend_platform.api.path_params": ("parse_uuid_path_param",),
    "backend_platform.api.model_binding": (
        "BoundPathArtifact",
        "ModelBinder",
        "ModelBinderRegistry",
        "ModelBindingContract",
        "RouteBoundValues",
        "RouteModelBindingStep",
        "RoutePathBinding",
        "RouteValueBindingStep",
        "ScopedModelBindingContract",
        "bind_model",
        "bind_scoped_model",
        "bound_path_builder",
        "model_binder_registry",
        "resolve_bound_model_parameter",
        "resolve_route_path_binding",
        "route_model_binding_step",
        "route_path_binding",
        "route_value_binding_step",
    ),
    "backend_platform.api.requests": (
        "define_form_request_endpoint",
        "define_request_collection_endpoint",
        "define_request_resource_endpoint",
        "request_collection_action",
        "request_collection_endpoint",
        "request_form_action",
        "request_resource_action",
        "request_resource_endpoint",
        "route_form_request_resource",
        "route_query_request_collection",
        "route_query_request_resource",
        "route_request_collection",
        "route_request_resource",
    ),
    "backend_platform.api.controllers": (
        "ControllerActionDescriptor",
        "ControllerDependencyParameterContract",
        "ControllerInvocationPlan",
        "ControllerInvocationPlanContract",
        "ControllerModelParameterContract",
        "controller_action",
        "controller_collection_action",
        "controller_resource_action",
    ),
    "backend_platform.api.dependencies": (
        "DependencyLifecycle",
        "InjectableAnnotationKind",
        "InjectableDeclarationContract",
        "InjectableParameterContract",
        "describe_injectable",
        "dependency_registry",
        "injectable",
    ),
    "backend_platform.proof": (
        "ProofBoundControllerInput",
        "ProofBoundIdentityContext",
    ),
    "backend_platform.api.response_artifacts": (
        "FileResponseArtifact",
        "NoContentResponseArtifact",
        "OptionalResourceResponseArtifact",
        "ResourceResponseArtifact",
        "accepted_resource_response",
        "accepted_resource_response_as",
        "collection_response",
        "collection_response_as",
        "created_resource_response",
        "created_resource_response_as",
        "file_response",
        "no_content_response",
        "optional_resource_response",
        "optional_resource_response_as",
        "resource_response",
        "resource_response_as",
        "resource_response_from_operation",
    ),
    "backend_platform.api.transport": (
        "accepted_from",
        "collection_from",
        "collection_response_contract",
        "created_from",
        "optional_from",
        "operation_response_contract",
        "response_contract",
        "render_accepted_resource",
        "render_accepted_resource_as",
        "render_accepted_resource_response",
        "render_collection",
        "render_collection_as",
        "render_collection_response",
        "render_created_resource",
        "render_created_resource_as",
        "render_created_resource_response",
        "render_file",
        "render_file_response",
        "render_no_content",
        "render_no_content_response",
        "render_optional_resource_response",
        "render_operation_resource",
        "render_resource",
        "render_resource_as",
        "render_resource_response",
        "resource_from",
        "status_from",
    ),
}

_EXPORTS = {
    export_name: (module_name, export_name)
    for module_name, export_names in _MODULE_EXPORTS.items()
    for export_name in export_names
}


def __getattr__(name: str):
    try:
        module_name, attribute_name = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc
    module = import_module(module_name)
    return getattr(module, attribute_name)


__all__ = list(_EXPORTS)
