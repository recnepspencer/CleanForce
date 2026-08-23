from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TypeVar

from django.db import transaction

from backend_platform.audit import AuditActor, AuditSubject
from backend_platform.audit.construction import build_audit_event
from backend_platform.audit.contracts import AuditMetadataValue
from backend_platform.audit.facade import record_audit_event
from backend_platform.crud.contracts import CrudAction, CrudMutationArtifact, CrudSubjectRef
from backend_platform.measurement import (
    MEASUREMENT_COUNTER_MUTATIONS,
    OperationMeter,
    measure_operation,
)
from backend_platform.measurement.contracts import MeasurementMetadataValue

MutationResultT = TypeVar("MutationResultT")
PayloadT = TypeVar("PayloadT")


def execute_crud_mutation(
    *,
    actor: AuditActor | None,
    resource_key: str,
    action: CrudAction,
    operation_key: str,
    audit_event_key: str | None,
    mutation: Callable[[], MutationResultT],
    payload_builder: Callable[[MutationResultT], PayloadT],
    subject_builder: Callable[[MutationResultT], CrudSubjectRef | None],
    audit_metadata_builder: Callable[[MutationResultT], Mapping[str, AuditMetadataValue]]
    | None = None,
    measurement_metadata: Mapping[str, MeasurementMetadataValue] | None = None,
    counter_builder: Callable[[MutationResultT], Mapping[str, int]] | None = None,
    workflow_key: str | None = None,
) -> CrudMutationArtifact[PayloadT]:
    base_measurement_metadata = dict(measurement_metadata or {})
    with (
        measure_operation(operation_key, metadata=base_measurement_metadata) as meter,
        transaction.atomic(),
    ):
        result = mutation()
        artifact = _build_crud_mutation_artifact(
            resource_key=resource_key,
            action=action,
            operation_key=operation_key,
            audit_event_key=audit_event_key,
            workflow_key=workflow_key,
            result=result,
            payload_builder=payload_builder,
            subject_builder=subject_builder,
            audit_metadata_builder=audit_metadata_builder,
            measurement_metadata=base_measurement_metadata,
            counter_builder=counter_builder,
        )
        _record_mutation_counters(meter, artifact.measurement_counters)
        if artifact.audit_event_key is not None and artifact.subject is not None:
            record_audit_event(
                build_audit_event(
                    event_key=artifact.audit_event_key,
                    actor=actor,
                    subject=_to_audit_subject(artifact.subject),
                    metadata=artifact.audit_metadata,
                )
            )
    return artifact


def _build_crud_mutation_artifact(
    *,
    resource_key: str,
    action: CrudAction,
    operation_key: str,
    audit_event_key: str | None,
    workflow_key: str | None,
    result: MutationResultT,
    payload_builder: Callable[[MutationResultT], PayloadT],
    subject_builder: Callable[[MutationResultT], CrudSubjectRef | None],
    audit_metadata_builder: Callable[[MutationResultT], Mapping[str, AuditMetadataValue]] | None,
    measurement_metadata: dict[str, MeasurementMetadataValue],
    counter_builder: Callable[[MutationResultT], Mapping[str, int]] | None,
) -> CrudMutationArtifact[PayloadT]:
    audit_metadata = (
        dict(audit_metadata_builder(result)) if audit_metadata_builder is not None else {}
    )
    counters = {MEASUREMENT_COUNTER_MUTATIONS: 1}
    if counter_builder is not None:
        counters.update(dict(counter_builder(result)))
    return CrudMutationArtifact(
        resource_key=resource_key,
        action=action,
        operation_key=operation_key,
        payload=payload_builder(result),
        subject=subject_builder(result),
        workflow_key=workflow_key,
        audit_event_key=audit_event_key,
        audit_metadata=audit_metadata,
        measurement_metadata=dict(measurement_metadata),
        measurement_counters=counters,
    )


def _record_mutation_counters(
    meter: OperationMeter,
    counters: Mapping[str, int],
) -> None:
    for counter_name, increment_by in counters.items():
        meter.increment(counter_name, increment_by)


def _to_audit_subject(subject: CrudSubjectRef) -> AuditSubject:
    return AuditSubject(
        domain=subject.domain,
        entity_type=subject.entity_type,
        entity_id=subject.entity_id,
    )
