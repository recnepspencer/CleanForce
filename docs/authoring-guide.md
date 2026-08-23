# CleanForce authoring guide

This is the short map for changing CleanForce without reverse-engineering ownership from the test
suite. It describes stable boundaries, not every internal module.

## Choose the owner first

| Change | Start here | Keep outside CleanForce |
| --- | --- | --- |
| API composition or reusable HTTP behavior | `backend_platform/api` and its public facade | consumer business routes and schemas |
| Authorization primitives | `backend_platform/authorization` | application roles, permission names, and policy data |
| Durable background work | `backend_platform/jobs` | worker deployment, scheduling, and broker operations |
| Audit behavior | `backend_platform/audit` | product-specific event vocabulary |
| Attachments and conversion | `backend_platform/attachments` | storage vendors, credentials, and product ownership models |
| Realtime contracts | `backend_platform/realtime` | broker selection, credentials, and process topology |
| Local identity or sessions | `cleanforce_identity` | organizations, memberships, and application permissions |
| Optional SAML mechanics | `cleanforce_identity/authentication` | provider choice, trust, claims, and provisioning |
| Consumer composition example | `examples/django_consumer` | reusable runtime behavior |
| Repository enforcement | `scripts/check_platform.py` and the direct verifier | certification ledgers and tests-of-tests |

The nearest public `__init__.py`, `facade.py`, or `api.py` is the stable consumer surface. Internal
modules can change and should not become documented consumer imports accidentally.

## Shape of a normal change

1. Identify whether the meaning belongs to the platform, identity, or the consuming application.
2. Define or extend the narrow public contract at that owner.
3. Implement the mechanism behind the owner; inject consumer-specific effects through a typed
   adapter or Django setting only when the consumer must choose them.
4. Export an intentionally public capability through its facade.
5. Add the smallest direct test at the behavior boundary that could regress.
6. Update the relevant usage document if the public contract changed.
7. Run a focused test, then `python scripts/check_platform.py full`.

Use `release` as well when the change can affect installation, dependencies, migrations, package
data, public examples, or the wheel/sdist boundary.

## Route and OpenAPI authority

Create the application API with `backend_platform.api.create_api`, declare routes with
`define_http_endpoint` or the higher-level request/resource endpoint helpers, and expose that API
from the root URL configuration. Materializing `api.urls` rejects any executable API operation
that has no matching platform declaration.

The same governed API generates its OpenAPI document:

```bash
python manage.py generate_platform_openapi --output generated/openapi.json
```

If the consuming project commits that document, add
`python manage.py generate_platform_openapi --output generated/openapi.json --check` to its own
drift checks. Ordinary Django URLs such as an admin or health endpoint are not API routes and are
outside this OpenAPI contract.

## Public boundary example

A consumer registers a job through the facade:

```python
from backend_platform.jobs import register_job_handler

register_job_handler("search.rebuild", rebuild_search_index)
```

The handler and its business meaning remain consumer-owned. CleanForce owns registration,
durability, retries, and conflict behavior. Adding a provider-specific search client to the job
runtime would cross the boundary; adding a typed job contract or correcting durable execution
belongs in the platform.

The same pattern applies elsewhere: CleanForce owns reusable lifecycle guarantees, while the
consumer supplies business meaning and external-system choices.

## Database and migration changes

- Put a platform operational model and migration under `backend_platform`.
- Put generic managed-user or authentication state under `cleanforce_identity`.
- Put application entities in the consuming project.
- Run the focused database test and `python scripts/check_platform.py full`; migration drift is
  part of that lane.
- Do not introduce organization, workflow, project-management, or other product models to make a
  generic capability convenient.

## Tests and enforcement

Select evidence by causal risk:

- pure contract or adapter mechanics: focused unit test;
- Django persistence, session, or transaction behavior: integration test;
- package/import claim: packaging test or the clean consumer;
- custom repository rule: one valid and one representative invalid case.

Do not multiply equivalent fixtures or test whether another test fails. The canonical commands are
ordinary composition, not a certification framework. See
[Direct architecture enforcement](coding-guidelines/architecture-enforcement.md).

## Inspection and failures

`scripts/check_platform.py` stops at the first failed named check. Run that tool directly when its
diagnostic is sufficient; run the named verifier or focused pytest target when more detail is
needed. Common ownership signals are:

- package-boundary failure: a runtime or consumer import crossed an allowed package boundary;
- product-neutrality failure: source-product meaning leaked into shipped code, metadata, or docs;
- composition failure: handwritten executable source exceeded 400 physical lines;
- migration drift: model state changed without its owner migration;
- undeclared route: executable API behavior bypassed the platform endpoint helpers;
- clean-consumer failure: the built artifact depends on checkout state, optional undeclared code,
  or consumer configuration.

Build output, caches, editable metadata, and the example SQLite database are ignored residue and
must not be committed.

## Current limits

- The supported cell is Python 3.13 and Django 5.2.x.
- SAML is optional and disabled until a consumer supplies complete trust and mapping.
- CleanForce owns no deployment stack or public publication workflow.
- The repository is private and unlicensed; no public license or redistribution permission is
  granted.

## Related docs

- [Installation](installation.md)
- [Backend architecture](architecture/backend-platform.md)
- [Authentication](authentication.md)
- [Extension points](extension-points.md)
- [Contributor workflow](contributor-workflow.md)
- [Governing specification](specs/cleanforce-platform-spec.md)
