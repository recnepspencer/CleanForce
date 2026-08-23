from __future__ import annotations

from backend_platform.attachments import (
    ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME,
    handle_attachment_artifact_conversion_job,
)
from backend_platform.audit.constants import AUDIT_RECORD_EVENT_JOB_NAME
from backend_platform.audit.persistence import _record_audit_event_from_job
from backend_platform.measurement.constants import MEASUREMENT_RECORD_OPERATION_JOB_NAME
from backend_platform.measurement.persistence import _record_measurement_from_job
from backend_platform.providers import PlatformProviderBase, PlatformProviderContract


class BackendPlatformInfrastructureProvider(PlatformProviderBase):
    contract = PlatformProviderContract(key="backend_platform.infrastructure", order=-100)

    def register_bindings(self) -> None:
        self.registrar.register_job_handler(
            AUDIT_RECORD_EVENT_JOB_NAME,
            _record_audit_event_from_job,
        )
        self.registrar.register_job_handler(
            MEASUREMENT_RECORD_OPERATION_JOB_NAME,
            _record_measurement_from_job,
        )
        self.registrar.register_job_handler(
            ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME,
            handle_attachment_artifact_conversion_job,
        )


__all__ = ["BackendPlatformInfrastructureProvider"]
