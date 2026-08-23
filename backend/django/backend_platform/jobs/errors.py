from __future__ import annotations


class JobIdempotencyConflictError(RuntimeError):
    def __init__(self, *, idempotency_key: str, job_name: str) -> None:
        super().__init__(
            f"Existing job for idempotency_key={idempotency_key!r} does not match {job_name!r}."
        )
        self.idempotency_key = idempotency_key
        self.job_name = job_name


class JobHandlerRegistrationConflictError(RuntimeError):
    def __init__(self, *, job_name: str) -> None:
        super().__init__(f"A different handler is already registered for job {job_name!r}.")
        self.job_name = job_name


__all__ = ["JobHandlerRegistrationConflictError", "JobIdempotencyConflictError"]
