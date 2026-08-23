from __future__ import annotations

from backend_platform.crud.contracts import CrudMutationArtifact
from backend_platform.operations.contracts import OperationResult, PayloadT


def operation_result(
    *,
    resource_key: str,
    operation_key: str,
    payload: PayloadT,
    status_code: int = 200,
) -> OperationResult[PayloadT]:
    return OperationResult(
        resource_key=resource_key,
        operation_key=operation_key,
        payload=payload,
        status_code=status_code,
    )


def operation_result_from_crud_artifact(
    artifact: CrudMutationArtifact[PayloadT],
    *,
    status_code: int = 200,
) -> OperationResult[PayloadT]:
    return OperationResult(
        resource_key=artifact.resource_key,
        operation_key=artifact.operation_key,
        payload=artifact.payload,
        status_code=status_code,
        artifact_id=artifact.artifact_id,
        occurred_at=artifact.occurred_at,
        audit_event_key=artifact.audit_event_key,
        audit_metadata=dict(artifact.audit_metadata),
        measurement_metadata=dict(artifact.measurement_metadata),
        measurement_counters=dict(artifact.measurement_counters),
    )


__all__ = [
    "operation_result",
    "operation_result_from_crud_artifact",
]
