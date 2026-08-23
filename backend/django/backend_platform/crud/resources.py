from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Generic, TypeVar

from django.http import HttpRequest

from backend_platform.audit import AuditActor
from backend_platform.audit.contracts import AuditMetadataValue
from backend_platform.crud.contracts import CrudAction, CrudReadArtifact, CrudSubjectRef
from backend_platform.crud.recording import execute_crud_mutation
from backend_platform.measurement import measure_operation
from backend_platform.measurement.contracts import MeasurementMetadataValue

AuthContextT = TypeVar("AuthContextT")
PayloadT = TypeVar("PayloadT")
MutationResultT = TypeVar("MutationResultT")
ResourceIdT = TypeVar("ResourceIdT")


@dataclass(frozen=True)
class CrudCollectionOperation(Generic[AuthContextT, PayloadT]):
    resource_key: str
    operation_key: str
    authorize: Callable[[HttpRequest], AuthContextT]
    selector: Callable[[AuthContextT], Iterable[PayloadT]]


@dataclass(frozen=True)
class CrudDetailOperation(Generic[AuthContextT, ResourceIdT, PayloadT]):
    resource_key: str
    operation_key: str
    authorize: Callable[[HttpRequest], AuthContextT]
    selector: Callable[[AuthContextT, ResourceIdT], PayloadT]
    subject_builder: Callable[[AuthContextT, ResourceIdT, PayloadT], CrudSubjectRef | None]


@dataclass(frozen=True)
class CrudMutationOperation(Generic[AuthContextT, MutationResultT, PayloadT]):
    resource_key: str
    action: CrudAction
    operation_key: str
    audit_event_key: str | None
    authorize: Callable[[HttpRequest], AuthContextT]
    actor_builder: Callable[[AuthContextT], AuditActor | None]
    payload_builder: Callable[[AuthContextT, MutationResultT], PayloadT]
    subject_builder: Callable[[AuthContextT, MutationResultT], CrudSubjectRef | None]
    audit_metadata_builder: Callable[[AuthContextT, MutationResultT], dict[str, AuditMetadataValue]]
    measurement_metadata_builder: (
        Callable[[AuthContextT], dict[str, MeasurementMetadataValue]] | None
    ) = None


def run_collection_operation(
    request: HttpRequest,
    operation: CrudCollectionOperation[AuthContextT, PayloadT],
    *,
    extra_measurement_metadata: Mapping[str, MeasurementMetadataValue] | None = None,
    workflow_key: str | None = None,
) -> tuple[PayloadT, ...]:
    auth_context = operation.authorize(request)
    measurement_metadata = dict(extra_measurement_metadata or {})
    with measure_operation(operation.operation_key, metadata=measurement_metadata):
        payload = tuple(operation.selector(auth_context))
        artifact = CrudReadArtifact(
            resource_key=operation.resource_key,
            action=CrudAction.LIST,
            operation_key=operation.operation_key,
            payload=payload,
            workflow_key=workflow_key,
            measurement_metadata=measurement_metadata,
        )
        return artifact.payload


def run_detail_operation(
    request: HttpRequest,
    operation: CrudDetailOperation[AuthContextT, ResourceIdT, PayloadT],
    *,
    resource_id: ResourceIdT,
    extra_measurement_metadata: Mapping[str, MeasurementMetadataValue] | None = None,
    workflow_key: str | None = None,
) -> PayloadT:
    auth_context = operation.authorize(request)
    measurement_metadata = dict(extra_measurement_metadata or {})
    with measure_operation(operation.operation_key, metadata=measurement_metadata):
        payload = operation.selector(auth_context, resource_id)
        artifact = CrudReadArtifact(
            resource_key=operation.resource_key,
            action=CrudAction.DETAIL,
            operation_key=operation.operation_key,
            payload=payload,
            subject=operation.subject_builder(auth_context, resource_id, payload),
            workflow_key=workflow_key,
            measurement_metadata=measurement_metadata,
        )
        return artifact.payload


def run_mutation_operation(
    request: HttpRequest,
    operation: CrudMutationOperation[AuthContextT, MutationResultT, PayloadT],
    *,
    mutation: Callable[[AuthContextT], MutationResultT],
    extra_measurement_metadata: Mapping[str, MeasurementMetadataValue] | None = None,
    workflow_key: str | None = None,
) -> PayloadT:
    auth_context = operation.authorize(request)
    artifact = execute_crud_mutation(
        actor=operation.actor_builder(auth_context),
        resource_key=operation.resource_key,
        action=operation.action,
        operation_key=operation.operation_key,
        audit_event_key=operation.audit_event_key,
        mutation=lambda: mutation(auth_context),
        payload_builder=lambda result: operation.payload_builder(auth_context, result),
        subject_builder=lambda result: operation.subject_builder(auth_context, result),
        audit_metadata_builder=lambda result: operation.audit_metadata_builder(
            auth_context, result
        ),
        measurement_metadata=_build_mutation_measurement_metadata(
            auth_context,
            operation,
            extra_measurement_metadata,
        ),
        workflow_key=workflow_key,
    )
    return artifact.payload


def _build_mutation_measurement_metadata(
    auth_context: AuthContextT,
    operation: CrudMutationOperation[AuthContextT, MutationResultT, PayloadT],
    extra_measurement_metadata: Mapping[str, MeasurementMetadataValue] | None,
) -> dict[str, MeasurementMetadataValue]:
    metadata = dict(extra_measurement_metadata or {})
    if operation.measurement_metadata_builder is not None:
        metadata.update(operation.measurement_metadata_builder(auth_context))
    return metadata
