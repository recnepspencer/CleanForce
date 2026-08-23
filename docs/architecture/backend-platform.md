# Backend platform contract

CleanForce is split into three runtime ownership zones:

- `backend/django/backend_platform` owns reusable request, API, authorization,
  audit, jobs, measurement, persistence, attachment, realtime, HTTP, and
  compiler contracts.
- `backend/django/cleanforce_identity` owns local identity, credentials,
  sessions, recovery, reauthentication, impersonation, and the optional SAML
  protocol mechanics.
- `examples/django_consumer/config` is only a demonstration composition root.
  An installing project supplies its own settings, URLs, middleware, database,
  email backend, provider trust, claim mapping, and deployment.

The distribution boundary is part of the contract. The example consumer is
executed from a temporary directory after installing the just-built wheel into
a fresh environment. It must run without `PYTHONPATH`, editable installation,
repository tests, or optional provider packages; the consumer owns the Django
composition while the wheel supplies the runtime packages and migrations.

`backend_platform` never imports identity or consumer code. Identity depends
on public platform facades and does not import compiler or repository-verifier
internals. Consumer applications own business domains, organizations, groups,
roles, permissions, and application-specific authorization facts.

The access platform carries only stable fact primitives: authority,
relationships, history, collection scope, and evidence. Consumer policy
modules supply their own vocabulary through `AccessApplicationFact` records;
the platform does not define product-owned classification, qualification, or
workflow taxonomies. Resource scope names are also open, consumer-owned
strings; the platform carries and compares them without defining application
resource categories.

Request contracts follow the same boundary. CleanForce provides generic
identity/path/payload/query mechanics; consuming applications define the path
contract and the meaning of each identifier. The platform does not prescribe a
consumer-specific business-scope mixin.

HTTP response artifacts, status semantics, and Django Ninja rendering belong
to `backend_platform.api`. The sibling `backend_platform.resources` package
owns only transport-neutral resource contracts and projections; it does not
carry HTTP status, file-response, or no-content behavior.

## Extension boundary

CleanForce is provider-neutral. Local email/password authentication and signed
recovery work with no external provider configuration. A consumer may supply a
typed `IDENTITY_PROVIDER_ADAPTER` with `map_claims()` and `resolve_identity()`
methods when it chooses to enable an external provider. The consumer owns
provider selection, trust, credentials, certificates, endpoints, claim
mapping, existing-user resolution, provisioning, directory synchronization,
and recovery policy.

The platform's optional SAML extra owns protocol parsing, validation, metadata,
and conversion into provider-neutral claims. It does not select or contact an
identity provider when runtime mode is `disabled`.

## Database ownership

`backend_platform` owns platform operational tables. `cleanforce_identity`
owns only the generic managed user table and its identity migration. Consumer
applications own organization, membership, group, role, and business-domain
models. CleanForce does not require a foreign-key-less reference design.

## Jobs and realtime

The job package owns a small durable runtime: dispatch writes `PlatformJobRecord`, registered
handlers consume `RuntimeQueuedJobRecord`, and `run_platform_worker` or `run_platform_jobs`
executes pending rows. A job object supplies its semantic name, JSON payload, idempotency key,
metadata, and maximum attempts. There is no second declaration or policy model whose values can
drift from execution. Handler names cannot be rebound to a different callback. Attachment artifact
registration and its conversion job are committed in one transaction, so enqueue failure rolls
back the new pending artifact rather than stranding it. Consuming projects own their worker process,
scheduling, broker choice, and operational SLOs.

Realtime contracts are transport-neutral. The public `backend_platform.realtime` facade defines
envelopes, codecs, broadcasters, live authorities, and the optional ASGI composition function.
Consumers choose whether to provide an in-memory or external pub/sub transport and remain
responsible for broker credentials, process topology, connection limits, and deployment routing.

## Generated outputs

CleanForce currently commits no generated OpenAPI document, client, route graph, or other derived
artifact. Therefore the repository has no generated-output drift command beyond Django migration
drift. The documented `create_api` surface is closed-world: every executable API operation must
have a platform route declaration, and `generate_platform_openapi` renders that same root API.
Consumers of the sealed compiled-HTTP surface may instead use `generate_compiled_api_artifacts`
for its OpenAPI and TypeScript artifacts. When an installing project commits generated output, that
project owns the destination and corresponding `--check` invocation. A future CleanForce-owned
generated artifact must name its canonical input and be added to `check_platform.py full` in the
same change.

## Operational rules

1. Keep provider credentials, certificates, and deployment secrets out of
   source control.
2. Keep application domains in the consuming project and expose their facts
   through public platform contracts.
3. Run the canonical full lane and clean distribution check before creating a private release
   artifact. Public publication is outside the current scope.
