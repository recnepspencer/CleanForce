# Extension points

CleanForce keeps project-specific infrastructure and business meaning outside
the reusable packages.

## Identity provider adapter

Set `IDENTITY_PROVIDER_ADAPTER` to a consumer-owned object implementing:

```python
class IdentityProviderAdapter(Protocol):
    def map_claims(self, claims: Mapping[str, object]) -> ExternalIdentityClaims: ...
    def resolve_identity(self, claims: ExternalIdentityClaims) -> IdentityProviderIdentity: ...
```

The adapter owns provider-specific claim names, local identity mapping,
provisioning policy, and trust decisions. CleanForce validates that the
configured object exposes both methods before using it. For SAML, the adapter
receives the subject under `sub` plus the provider's raw attribute mapping and
must first return provider-neutral claims, then resolve those claims to an
existing local `user_id`. CleanForce never creates or reactivates a local user
from provider claims. An absent adapter means no external provider adapter is
active; local authentication remains available.

Both methods are synchronous and run only after the protocol implementation has validated the
provider response. `map_claims()` must be effect-free. `resolve_identity()` returns the UUID of an
existing active local user; it must not rely on CleanForce to create, reactivate, or relink an
account. Exceptions fail the login before session rotation. The consumer owns any provider API
timeouts, credentials, and observability used inside its adapter.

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

## SAML protocol

Install `cleanforce-backend-platform[saml]` and configure the
`IDENTITY_PROVIDER_SAML_*` settings only after the consuming project chooses
its identity provider and supplies trust material. CleanForce configures the
optional protocol library in strict mode with signed assertions required,
handles its validated response/error boundary, and builds service-provider metadata.
The ACS accepts a cross-site provider POST only after a same-session login start
and requires the response to correlate to that request.
The consuming project owns the provider, certificates, endpoints, callback
origins, claim mapping, local identity resolution, provisioning, directory
synchronization, and logout policy.

The protocol adapter performs no background directory work and stores no provider credentials.
Configuration is validated on the first enabled protocol operation, before identity effects.
Disabled mode does not import or contact the optional protocol implementation.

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
