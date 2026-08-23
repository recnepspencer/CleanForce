from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from backend_platform.persistence.contracts import AuditRecord, OperationMeasurementRecord


class DjangoAuditSink:
    """Commit compiled mutation provenance in the mutation transaction."""

    def record(self, record: AuditRecord) -> None:
        from backend_platform.audit.contracts import AuditActor, AuditEvent, AuditSubject
        from backend_platform.audit.facade import record_audit_event
        from backend_platform.authorization import ActingMode

        record_audit_event(
            AuditEvent(
                event_key=record.event_key,
                occurred_at=datetime.now(UTC),
                actor=AuditActor(
                    user_id=_uuid(record.context.actor_id),
                    email=record.context.actor_email,
                    principal_id=_uuid(record.context.principal_id),
                    effective_user_id=_uuid(record.context.effective_subject_id),
                    effective_email=record.context.effective_subject_email,
                    is_impersonating=(record.context.acting_mode is ActingMode.IMPERSONATION),
                ),
                subject=AuditSubject(
                    domain=record.subject_domain,
                    entity_type=record.target_entity_type or "operation",
                    entity_id=record.target_entity_id or record.operation_id,
                ),
                metadata={
                    "operation_id": record.operation_id,
                    "audit_category": record.category.value,
                    "correlation_id": record.context.correlation_id,
                    "acting_mode": record.context.acting_mode.value,
                    "impersonation_session_id": record.context.impersonation_session_id,
                    "authority_scope_id": record.context.authority_scope_id,
                    "authorization_policy_id": record.authorization.policy_id,
                    "authorization_capability_id": record.authorization.capability_id,
                    "authorization_scope_kind": record.authorization.scope_kind,
                    "authorization_scope_id": record.authorization.scope_id,
                    "authorization_grant_ids": ",".join(record.authorization.grant_ids),
                    "authorization_origin_policy_id": record.authorization.grant_origin,
                    **dict(record.metadata),
                },
            )
        )


class DjangoMeasurementSink:
    def record(self, record: OperationMeasurementRecord) -> None:
        from backend_platform.measurement import MEASUREMENT_COUNTER_MUTATIONS
        from backend_platform.measurement.contracts import (
            OperationMeasurement,
            OperationMeasurementOutcome,
        )
        from backend_platform.measurement.facade import record_operation_measurement

        measurement_outcome = (
            OperationMeasurementOutcome.SUCCEEDED
            if record.outcome == "success"
            else OperationMeasurementOutcome.FAILED
        )
        record_operation_measurement(
            OperationMeasurement(
                operation_key=record.measurement_key,
                recorded_at=datetime.now(UTC),
                outcome=measurement_outcome,
                duration_ms=record.duration_ms,
                failure_class=record.failure_class,
                counters={MEASUREMENT_COUNTER_MUTATIONS: 1} if record.mutation else {},
                metadata={},
            )
        )


class DatabaseInvariantEnforcer:
    """Reject undeclared invariant claims; PostgreSQL enforces the declared set."""

    def __init__(self, *invariant_ids: str) -> None:
        self._invariant_ids = frozenset(invariant_ids)

    def enforce(self, invariant_id: str, value: object) -> None:
        del value
        if invariant_id not in self._invariant_ids:
            raise RuntimeError(f"undeclared database invariant: {invariant_id}")

    def semantic_configuration(self) -> tuple[tuple[str, object], ...]:
        return (("invariant_ids", tuple(sorted(self._invariant_ids))),)


def _uuid(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


__all__ = ["DatabaseInvariantEnforcer", "DjangoAuditSink", "DjangoMeasurementSink"]
