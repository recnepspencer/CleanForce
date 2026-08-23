from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from django.http import HttpRequest
from ninja import Router

from backend_platform.crud.api import (
    CrudCollectionRoute,
    CrudMutationRoute,
    CrudResourceDefinition,
    build_resource_router,
)
from backend_platform.crud.contracts import CrudAction
from backend_platform.crud.resources import (
    CrudDetailOperation,
    CrudMutationOperation,
    run_collection_operation,
    run_detail_operation,
    run_mutation_operation,
)
from backend_platform.crud.standard_contracts import (
    AnyStandardCrudResourceDefinition,
    StandardCrudDeviationKind,
    StandardCrudResourceDefinition,
)
from backend_platform.measurement.contracts import MeasurementMetadataValue

AuthContextT = TypeVar("AuthContextT")
ResourceIdT = TypeVar("ResourceIdT")
ListPayloadT = TypeVar("ListPayloadT")
DetailPayloadT = TypeVar("DetailPayloadT")
CreatePayloadT = TypeVar("CreatePayloadT")
UpdatePayloadT = TypeVar("UpdatePayloadT")
StatusPayloadT = TypeVar("StatusPayloadT")
CreateInputT = TypeVar("CreateInputT")
UpdateInputT = TypeVar("UpdateInputT")
CreateMutationResultT = TypeVar("CreateMutationResultT")
UpdateMutationResultT = TypeVar("UpdateMutationResultT")
DeleteMutationResultT = TypeVar("DeleteMutationResultT")


def build_standard_resource_router(
    definition: StandardCrudResourceDefinition[
        AuthContextT,
        ResourceIdT,
        ListPayloadT,
        DetailPayloadT,
        CreatePayloadT,
        UpdatePayloadT,
        StatusPayloadT,
        CreateInputT,
        UpdateInputT,
        CreateMutationResultT,
        UpdateMutationResultT,
        DeleteMutationResultT,
    ],
    *,
    list_handler: Callable[..., tuple[ListPayloadT, ...]],
    create_handler: Callable[..., CreatePayloadT],
    detail_handler: Callable[..., DetailPayloadT] | None = None,
    update_handler: Callable[..., UpdatePayloadT] | None = None,
    delete_handler: Callable[..., StatusPayloadT] | None = None,
) -> Router:
    _validate_standard_resource_definition(definition)

    detail_route = _build_optional_route(
        definition=definition,
        path=definition.detail_path,
        response=definition.detail_response,
        operation=definition.detail_operation,
        handler=detail_handler,
        operation_name="detail",
    )
    update_route = _build_optional_route(
        definition=definition,
        path=definition.update_path,
        response=definition.update_response,
        operation=definition.update_operation,
        handler=update_handler,
        operation_name="update",
    )
    delete_route = _build_optional_route(
        definition=definition,
        path=definition.delete_path,
        response=definition.delete_response,
        operation=definition.delete_operation,
        handler=delete_handler,
        operation_name="delete",
        require_handler=True,
        require_path=True,
    )

    if definition.list_operation is None:
        raise ValueError(f"{definition.tag} must define a list operation.")
    if definition.create_operation is None or definition.create_service is None:
        raise ValueError(f"{definition.tag} must define a create operation and service.")

    return build_resource_router(
        CrudResourceDefinition(
            tag=definition.tag,
            list_route=CrudCollectionRoute(
                path=definition.list_path,
                resource_key=definition.list_operation.resource_key,
                handler=list_handler,
                response=definition.list_response,
            ),
            detail_route=detail_route,
            create_route=CrudMutationRoute(
                path=definition.create_path,
                resource_key=definition.create_operation.resource_key,
                handler=create_handler,
                response=definition.create_response,
                status_code=201,
            ),
            update_route=update_route,
            delete_route=delete_route,
        )
    )


def run_standard_list(
    request: HttpRequest,
    definition: StandardCrudResourceDefinition[
        AuthContextT,
        ResourceIdT,
        ListPayloadT,
        DetailPayloadT,
        CreatePayloadT,
        UpdatePayloadT,
        StatusPayloadT,
        CreateInputT,
        UpdateInputT,
        CreateMutationResultT,
        UpdateMutationResultT,
        DeleteMutationResultT,
    ],
) -> tuple[ListPayloadT, ...]:
    if definition.list_operation is None:
        raise NotImplementedError(f"{definition.tag} does not define a standard list operation.")
    return run_collection_operation(
        request,
        definition.list_operation,
        extra_measurement_metadata=_workflow_measurement_metadata(definition, CrudAction.LIST),
        workflow_key=_workflow_key(definition, CrudAction.LIST),
    )


def run_standard_detail(
    request: HttpRequest,
    definition: StandardCrudResourceDefinition[
        AuthContextT,
        ResourceIdT,
        ListPayloadT,
        DetailPayloadT,
        CreatePayloadT,
        UpdatePayloadT,
        StatusPayloadT,
        CreateInputT,
        UpdateInputT,
        CreateMutationResultT,
        UpdateMutationResultT,
        DeleteMutationResultT,
    ],
    resource_id: str,
) -> DetailPayloadT:
    if definition.detail_operation is None:
        raise NotImplementedError(f"{definition.tag} does not define a standard detail operation.")
    parsed_id = definition.id_parser(resource_id)
    return run_detail_operation(
        request,
        definition.detail_operation,
        resource_id=parsed_id,
        extra_measurement_metadata=_workflow_measurement_metadata(definition, CrudAction.DETAIL),
        workflow_key=_workflow_key(definition, CrudAction.DETAIL),
    )


def run_standard_create(
    request: HttpRequest,
    definition: StandardCrudResourceDefinition[
        AuthContextT,
        ResourceIdT,
        ListPayloadT,
        DetailPayloadT,
        CreatePayloadT,
        UpdatePayloadT,
        StatusPayloadT,
        CreateInputT,
        UpdateInputT,
        CreateMutationResultT,
        UpdateMutationResultT,
        DeleteMutationResultT,
    ],
    data: CreateInputT,
) -> CreatePayloadT:
    if definition.create_operation is None or definition.create_service is None:
        raise NotImplementedError(f"{definition.tag} does not define a standard create operation.")
    return run_mutation_operation(
        request,
        definition.create_operation,
        mutation=definition.create_service(data),
        extra_measurement_metadata=_workflow_measurement_metadata(definition, CrudAction.CREATE),
        workflow_key=_workflow_key(definition, CrudAction.CREATE),
    )


def run_standard_update(
    request: HttpRequest,
    definition: StandardCrudResourceDefinition[
        AuthContextT,
        ResourceIdT,
        ListPayloadT,
        DetailPayloadT,
        CreatePayloadT,
        UpdatePayloadT,
        StatusPayloadT,
        CreateInputT,
        UpdateInputT,
        CreateMutationResultT,
        UpdateMutationResultT,
        DeleteMutationResultT,
    ],
    resource_id: str,
    data: UpdateInputT,
) -> UpdatePayloadT:
    if definition.update_operation is None or definition.update_service is None:
        raise NotImplementedError(f"{definition.tag} does not define a standard update operation.")
    parsed_id = definition.id_parser(resource_id)
    return run_mutation_operation(
        request,
        definition.update_operation,
        mutation=definition.update_service(parsed_id, data),
        extra_measurement_metadata=_workflow_measurement_metadata(definition, CrudAction.UPDATE),
        workflow_key=_workflow_key(definition, CrudAction.UPDATE),
    )


def run_standard_delete(
    request: HttpRequest,
    definition: StandardCrudResourceDefinition[
        AuthContextT,
        ResourceIdT,
        ListPayloadT,
        DetailPayloadT,
        CreatePayloadT,
        UpdatePayloadT,
        StatusPayloadT,
        CreateInputT,
        UpdateInputT,
        CreateMutationResultT,
        UpdateMutationResultT,
        DeleteMutationResultT,
    ],
    resource_id: str,
) -> StatusPayloadT:
    if definition.delete_operation is None or definition.delete_service is None:
        raise NotImplementedError(f"{definition.tag} does not define a standard delete operation.")
    parsed_id = definition.id_parser(resource_id)
    return run_mutation_operation(
        request,
        definition.delete_operation,
        mutation=definition.delete_service(parsed_id),
        extra_measurement_metadata=_workflow_measurement_metadata(definition, CrudAction.DELETE),
        workflow_key=_workflow_key(definition, CrudAction.DELETE),
    )


def _build_optional_route(
    *,
    definition: AnyStandardCrudResourceDefinition,
    path: str | None,
    response: object | None,
    operation: CrudMutationOperation[Any, Any, Any] | CrudDetailOperation[Any, Any, Any] | None,
    handler: Callable[..., object] | None,
    operation_name: str,
    require_handler: bool = False,
    require_path: bool = False,
) -> CrudMutationRoute[object] | None:
    if path is None:
        if require_path:
            raise ValueError(f"{definition.tag} must define a {operation_name} path.")
        return None
    if response is None or operation is None or handler is None:
        raise ValueError(
            f"{definition.tag} defines a {operation_name} path without a complete {operation_name} configuration."
        )
    return CrudMutationRoute(
        path=path,
        resource_key=operation.resource_key,
        handler=handler,
        response=response,
    )


def _workflow_measurement_metadata(
    definition: AnyStandardCrudResourceDefinition,
    action: CrudAction,
) -> dict[str, MeasurementMetadataValue]:
    if definition.workflow_governance is None or not definition.workflow_governance.governs(action):
        return {}
    return definition.workflow_governance.measurement_metadata(action)


def _workflow_key(
    definition: AnyStandardCrudResourceDefinition,
    action: CrudAction,
) -> str | None:
    if definition.workflow_governance is None or not definition.workflow_governance.governs(action):
        return None
    return definition.workflow_governance.workflow_key


def _validate_standard_resource_definition(
    definition: AnyStandardCrudResourceDefinition,
) -> None:
    omitted_actions = _declared_deviation_actions(
        definition, StandardCrudDeviationKind.OMITTED_OPERATION
    )
    if definition.detail_path is None and CrudAction.DETAIL not in omitted_actions:
        raise ValueError(
            f"{definition.tag} omits detail without an explicit omitted-operation deviation."
        )
    if definition.update_path is None and CrudAction.UPDATE not in omitted_actions:
        raise ValueError(
            f"{definition.tag} omits update without an explicit omitted-operation deviation."
        )

    if definition.workflow_governance is None:
        return
    governed_actions = set(definition.workflow_governance.governed_actions)
    declared_workflow_actions = _declared_deviation_actions(
        definition,
        StandardCrudDeviationKind.WORKFLOW_GOVERNED,
    )
    if not governed_actions.issubset(declared_workflow_actions):
        raise ValueError(
            f"{definition.tag} defines workflow governance without matching workflow-governed deviations."
        )


def _declared_deviation_actions(
    definition: AnyStandardCrudResourceDefinition,
    kind: StandardCrudDeviationKind,
) -> set[CrudAction]:
    actions: set[CrudAction] = set()
    for deviation in definition.deviations:
        if deviation.kind is kind:
            actions.update(deviation.actions)
    return actions
