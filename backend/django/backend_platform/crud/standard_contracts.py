from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Generic, TypeVar

from backend_platform.crud.contracts import CrudAction
from backend_platform.crud.resources import (
    CrudCollectionOperation,
    CrudDetailOperation,
    CrudMutationOperation,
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


class StandardCrudDeviationKind(StrEnum):
    OMITTED_OPERATION = "omitted_operation"
    CUSTOM_ACTION = "custom_action"
    WORKFLOW_GOVERNED = "workflow_governed"


@dataclass(frozen=True)
class CrudWorkflowGovernance:
    workflow_key: str
    governed_actions: tuple[CrudAction, ...]
    requires_electronic_signature: bool = False
    requires_independent_review: bool = False

    def governs(self, action: CrudAction) -> bool:
        return action in self.governed_actions

    def measurement_metadata(self, action: CrudAction) -> dict[str, MeasurementMetadataValue]:
        return {
            "workflow_key": self.workflow_key,
            "workflow_governed": True,
            "workflow_action": action.value,
            "workflow_requires_electronic_signature": self.requires_electronic_signature,
            "workflow_requires_independent_review": self.requires_independent_review,
        }


@dataclass(frozen=True)
class StandardCrudDeviation:
    kind: StandardCrudDeviationKind
    reason: str
    actions: tuple[CrudAction, ...] = ()


@dataclass(frozen=True)
class StandardCrudPerformanceBudget:
    list_max_queries: int | None = None
    detail_max_queries: int | None = None
    create_max_queries: int | None = None
    update_max_queries: int | None = None
    delete_max_queries: int | None = None


@dataclass(frozen=True)
class StandardCrudResourceDefinition(
    Generic[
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
    ]
):
    tag: str
    list_path: str
    create_path: str
    id_parser: Callable[[str], ResourceIdT]
    detail_path: str | None = None
    update_path: str | None = None
    delete_path: str | None = None
    list_response: object = object()
    detail_response: object | None = None
    create_response: object = object()
    update_response: object | None = None
    delete_response: object | None = None
    list_operation: CrudCollectionOperation[AuthContextT, ListPayloadT] | None = None
    detail_operation: CrudDetailOperation[AuthContextT, ResourceIdT, DetailPayloadT] | None = None
    create_operation: (
        CrudMutationOperation[AuthContextT, CreateMutationResultT, CreatePayloadT] | None
    ) = None
    update_operation: (
        CrudMutationOperation[AuthContextT, UpdateMutationResultT, UpdatePayloadT] | None
    ) = None
    delete_operation: (
        CrudMutationOperation[AuthContextT, DeleteMutationResultT, StatusPayloadT] | None
    ) = None
    create_service: (
        Callable[[CreateInputT], Callable[[AuthContextT], CreateMutationResultT]] | None
    ) = None
    update_service: (
        Callable[[ResourceIdT, UpdateInputT], Callable[[AuthContextT], UpdateMutationResultT]]
        | None
    ) = None
    delete_service: (
        Callable[[ResourceIdT], Callable[[AuthContextT], DeleteMutationResultT]] | None
    ) = None
    id_parameter_name: str = "id"
    deviations: tuple[StandardCrudDeviation, ...] = ()
    workflow_governance: CrudWorkflowGovernance | None = None
    performance_budget: StandardCrudPerformanceBudget | None = None


AnyStandardCrudResourceDefinition = StandardCrudResourceDefinition[
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
    Any,
]
