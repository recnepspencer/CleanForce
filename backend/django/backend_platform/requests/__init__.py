"""Curated lazy facade for typed request contracts and execution."""

from __future__ import annotations

_MODULE_EXPORTS: dict[str, tuple[str, ...]] = {
    "backend_platform.requests.authorization": ("authorize_request",),
    "backend_platform.requests.contracts": (
        "IdentityPathPayloadRequest",
        "IdentityPathQueryPayloadRequest",
        "IdentityPathQueryRequest",
        "IdentityPathRequest",
        "IdentityPayloadRequest",
        "IdentityQueryPayloadRequest",
        "IdentityQueryRequest",
        "IdentityRequest",
        "RequestBindingState",
        "RequestContract",
        "RequestOperationKind",
    ),
    "backend_platform.requests.errors": (
        "RequestAuthorizationError",
        "RequestBindingError",
        "RequestValidationError",
    ),
    "backend_platform.requests.execution": ("build_request", "normalize_request"),
    "backend_platform.requests.kits": (
        "AdminCollectionCreateRequest",
        "AdminPathCreateRequest",
        "AdminPathUpdateRequest",
        "GovernedAdminPathQueryRequest",
        "GovernedAdminPathRequest",
        "GovernedAdminQueryCollectionRequest",
        "GovernedAdminRequest",
        "GovernedIdentityPathPayloadRequest",
        "GovernedIdentityPathQueryRequest",
        "GovernedIdentityPathRequest",
        "GovernedIdentityQueryCollectionRequest",
        "GovernedIdentityQueryRequest",
        "GovernedIdentityRequest",
        "IdentityActionRequest",
        "IdentityCollectionCreateRequest",
        "IdentityPathActionRequest",
        "IdentityPathCreateRequest",
        "IdentityPathDeleteRequest",
        "IdentityPathUpdateRequest",
        "IdentityQueryCollectionRequest",
        "PagedAdminListQuery",
        "PagedAdminListRequest",
        "ProtectedAdminCollectionCreateRequest",
        "ProtectedAdminPathCreateRequest",
        "ProtectedAdminPathRequest",
        "ProtectedAdminPathUpdateRequest",
        "ProtectedIdentityCollectionCreateRequest",
        "ProtectedIdentityPathCreateRequest",
        "ProtectedIdentityPathDeleteRequest",
        "ProtectedIdentityPathRequest",
        "ProtectedIdentityPathUpdateRequest",
        "ProtectedMutationRequest",
        "ProtectedSelfPathlessUpdateRequest",
        "SelfPathlessUpdateRequest",
    ),
    "backend_platform.requests.preparation": ("RequestPreparation",),
    "backend_platform.requests.rules": (
        "RequestFieldRules",
        "RequestRule",
        "RequestRuleContext",
        "RequestRuleHandler",
        "array",
        "custom",
        "enum",
        "field_rules",
        "maximum",
        "minimum",
        "nullable",
        "optional",
        "required",
        "sometimes",
        "validate_request_rules",
    ),
}

_EXPORTS = {
    export_name: (module_name, export_name)
    for module_name, export_names in _MODULE_EXPORTS.items()
    for export_name in export_names
}


def __getattr__(name: str) -> object:
    try:
        module_name, attribute_name = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc
    return getattr(_load_module(module_name), attribute_name)


def _load_module(module_name: str) -> object:
    if module_name == "backend_platform.requests.authorization":
        import backend_platform.requests.authorization as module
    elif module_name == "backend_platform.requests.contracts":
        import backend_platform.requests.contracts as module
    elif module_name == "backend_platform.requests.errors":
        import backend_platform.requests.errors as module
    elif module_name == "backend_platform.requests.execution":
        import backend_platform.requests.execution as module
    elif module_name == "backend_platform.requests.kits":
        import backend_platform.requests.kits as module
    elif module_name == "backend_platform.requests.preparation":
        import backend_platform.requests.preparation as module
    elif module_name == "backend_platform.requests.rules":
        import backend_platform.requests.rules as module
    else:
        raise ImportError(f"Unsupported request facade module: {module_name}")
    return module


__all__ = list(_EXPORTS)
