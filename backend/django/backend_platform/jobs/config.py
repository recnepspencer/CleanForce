from __future__ import annotations

from django.conf import settings

from backend_platform.contracts import StrictContract


class JobRuntimeConfiguration(StrictContract):
    lease_seconds: int
    default_max_attempts: int
    retry_backoff_seconds: int


def get_job_runtime_configuration() -> JobRuntimeConfiguration:
    raw_config = getattr(settings, "BACKEND_PLATFORM_JOBS", {})
    return JobRuntimeConfiguration(
        lease_seconds=int(raw_config.get("LEASE_SECONDS", 60)),
        default_max_attempts=int(raw_config.get("DEFAULT_MAX_ATTEMPTS", 3)),
        retry_backoff_seconds=int(raw_config.get("RETRY_BACKOFF_SECONDS", 5)),
    )
