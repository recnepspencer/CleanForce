# Extension points

CleanForce keeps project-specific infrastructure and business meaning outside
the reusable packages.

## Impersonation authorization

Impersonation is denied unless the consuming project sets
`IDENTITY_IMPERSONATION_AUTHORIZER` to an object or import path implementing
the public contract:

```python
from cleanforce_identity.contracts import (
    ImpersonationAuthorization,
    ImpersonationAuthorizationRequest,
)


class SupportImpersonationPolicy:
    def authorize_impersonation(
        self,
        request: ImpersonationAuthorizationRequest,
    ) -> ImpersonationAuthorization:
        allowed, evidence = application_policy_decision(request)
        return ImpersonationAuthorization(
            allowed=allowed,
            policy_id="support.impersonation.v1",
            evidence=tuple(evidence),
        )
```

The consumer owns roles, permissions, and evidence meaning. CleanForce checks
the adapter configuration, requires evidence for an allowed result, applies
its own hard safety guards, requires fresh reauthentication, preserves actor
and effective-subject identities, and records the lifecycle. It never infers
impersonation permission from Django staff or superuser fields. An absent
adapter is a safe disabled configuration.

Authorization is synchronous and occurs before the impersonation session or lifecycle audit event
is created. Exceptions and malformed responses deny the operation. The consumer owns permission
data and evidence lookup; CleanForce owns fresh reauthentication, hard safety guards, signed
session state, expiry, and audit persistence.

## Attachment rendering and storage

Attachment conversion accepts consumer-owned PDF rendering and artifact
storage adapters through one public configuration boundary:

```python
from backend_platform.attachments import configure_attachment_conversion

configure_attachment_conversion(
    pdf_renderer=project_pdf_renderer,
    storage=project_artifact_storage,
)
```

`AttachmentPdfRenderer` converts supported source material into PDF bytes.
`AttachmentArtifactStorage` persists converted material, generates download
URLs, and returns stored bytes. CleanForce does not select an object-storage
vendor or bucket. Conversion and artifact delivery fail clearly until the
required consumer adapter has been configured.

Consumers also register typed source readers through
`register_attachment_source_reader`, `register_attachment_source_descriptor_reader`, and
`register_attachment_owner_inventory_reader`. Readers and renderer/storage methods are synchronous;
the durable conversion job invokes them outside the transaction that originally queued the work.
Adapters own external-service credentials and timeout policy. A conversion exception leaves the
artifact failed or eligible for the configured job retry rather than reporting it as ready.

## Durable job handlers

Register consumer handlers during application composition:

```python
from backend_platform.jobs import register_job_handler
from backend_platform.jobs.runtime import RuntimeQueuedJobRecord


def rebuild_search_index(job: RuntimeQueuedJobRecord) -> None:
    rebuild_from_payload(job.payload)


register_job_handler("search.rebuild", rebuild_search_index)
```

Handlers are synchronous worker callbacks. Dispatch stores JSON payload, metadata, idempotency key,
and maximum attempts in the platform database; `run_platform_worker` claims and executes rows.
Job names are unique process-wide: repeating the same function registration is idempotent, while a
different handler for an existing name raises `JobHandlerRegistrationConflictError` instead of
silently replacing the original authority.
Handlers own external timeouts and must raise on failure so the runtime can retry or mark the row
failed. The installing project owns worker processes, scheduling, and queue/broker integration.

## Realtime transport

`backend_platform.realtime` exposes `RealtimePubSubTransport`,
`RealtimeSubscribablePubSubTransport`, broadcasters, codecs, and `build_realtime_application`.
Transport publication and subscription are asynchronous. The consumer owns broker configuration,
credentials, reconnect/backpressure policy, process topology, and ASGI routing. With no external
transport composition, CleanForce does not contact a broker; in-memory components remain suitable
for local composition and tests.

## Project-owned infrastructure

Django settings, root URLs, middleware, database, email backend, queue,
object storage, realtime transport, deployment, and secrets are always
consumer-owned. Use the public `backend_platform` and `cleanforce_identity`
facades rather than importing private modules or repository tooling.
