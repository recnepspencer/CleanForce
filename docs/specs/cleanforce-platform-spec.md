# CleanForce reusable Django platform specification

Status: governing implementation specification  
Target repository: CleanForce  
Source context: the AuST backend platform, used only as transplant input and design evidence

## 1. Purpose

CleanForce will provide an installable, reusable Django platform foundation and a complete,
generic authentication package. It will preserve the useful backend-platform capabilities and
repository enforcement learned from AuST without becoming a renamed copy of the AuST product.

This specification fixes the destination architecture, ownership boundaries, migration order,
and release evidence. Implementation may choose private mechanics that do not alter those
decisions. Any change to package ownership, public contracts, supported authentication modes,
or release guarantees requires this specification to be revised before implementation improvises
a different answer.

CleanForce is intentionally maintained as a private, unlicensed repository. In this specification,
`release` means validation of an installable artifact for authorized private use. It does not mean
publication to a public package registry and grants no license or redistribution permission. Public
distribution is outside the current effort and requires a separately approved licensing,
attribution, metadata, and publication change.

The central claim is:

> A consuming Django project can install CleanForce, compose the generic platform and identity
> packages through documented public facades, use local authentication without an external
> identity provider, opt into provider integrations through explicit project-owned adapters, and
> rely on direct, reviewable repository checks that enforce the platform's architectural rules.

## 2. Current scaffold and validation posture

At the time this specification was authored, the CleanForce scaffold contains:

- an installable distribution declaration named `cleanforce-backend-platform`;
- a large `backend/django/backend_platform` package copied or derived from the source platform;
- an `backend/django/cleanforce_identity` package with users, sessions, local password authentication,
  password recovery, reauthentication, impersonation, and optional SAML behavior;
- a small runnable Django `config` package;
- initial CI, Ruff, Pyright, pre-commit, Django check, migration-drift, build, and pytest
  configuration;
- initial platform and authentication documentation;
- a repository check that rejects selected source-product terms; and
- extensive inherited platform testing and certification machinery, much of which is intentionally
  removed because it certifies tests and evidence artifacts instead of protecting runtime or
  repository behavior directly.

The repository currently has no committed files, which is expected for a greenfield bootstrap.
CleanForce has no earlier implementation that could serve as a behavioral baseline. Build
directories, distributions, caches, bytecode, and package metadata are present locally and are not
evidence of a valid release. Implementation must inventory the actual bootstrap candidate, record
the selected AuST revision as transplant provenance, and prove every retained surface. AuST is not
a CleanForce behavioral oracle, and this document does not certify a current file merely because
it exists.

The initial Python support declaration is Python 3.13 with Django 5.2.x. Phase 0 freezes that
scope without claiming dependency, source-compile, or wheel compatibility; Phase 3 must validate
the 3.13 consumer before another support cell is added. CI configuration alone is not evidence of
support.

## 3. Scope

This effort includes:

- the reusable Django platform runtime and its stable public facades;
- the generic identity and authentication package;
- local email/password authentication, password recovery, sessions, logout, reauthentication,
  user lifecycle, and security-governed impersonation;
- provider-neutral identity contracts and an optional generic SAML protocol adapter;
- generic authorization, API composition, execution, persistence, audit, measurement, jobs,
  attachment, realtime, HTTP, compiler, diagnostics, and testing foundations that survive the
  transplant inventory and genericity review;
- package metadata, dependency groups, build and clean-install verification;
- architecture and composition laws, linters, formatters, type checking, proportionate tests, CI,
  migration and generated-artifact drift checks, and agent-facing repository guidance;
- public, contributor, operator, and extension-author documentation; and
- explicit migration, compatibility, and narrowly scoped exception controls.

Retention is not automatic. A source capability is retained only if it serves a reusable platform
responsibility, has an honest public or internal owner, and can be proved without AuST product or
deployment context.

## 4. Non-goals

This effort does not include:

- the AuST PM board, workplace, QMS, MRS, or any other AuST product or business domain;
- AuST product routes, schemas, workflows, compatibility baselines, generated clients, fixtures,
  branding, names, sample data, or UI behavior;
- selecting, provisioning, or operating an identity-provider vendor;
- project credentials, certificates, secrets, public domains, callback origins, claim mappings,
  directory mappings, tenant mappings, or provider-specific API clients;
- choosing Docker, Kubernetes, a cloud, a database service, a reverse proxy, a queue service, an
  email service, a websocket service, or a deployment topology for consuming projects;
- carrying AuST's deploy workflows, branch/environment assumptions, local Authentik stack, image
  attestations, or workplace URLs into CleanForce as required platform behavior;
- implementing application business domains or a sample product;
- preserving source compatibility for AuST product consumers; or
- requiring foreign-key-less cross-domain references.

CleanForce may enforce dependency direction and public-facade imports. It must not adopt a rule
that prohibits ordinary Django foreign keys across domain boundaries or mandates identifier-only
references as part of this effort. Referential design remains a consuming-project decision unless
a later, separately approved specification governs it.

## 5. Transplant and prune principles

### 5.1 Target authority

CleanForce is the target and becomes the sole authority for its package contracts. AuST is a
read-only source reference. Source code shape is evidence of what exists, not authority over what
CleanForce must mean.

No AuST application package may become a dependency, compatibility layer, test oracle, or runtime
fallback. No CleanForce public name may imply an AuST product identity.

### 5.2 Copy first, clean second

The migration must preserve causal completeness before it optimizes or deletes:

1. Record the exact source repository and revision plus the retained capability roots.
2. Copy the selected generic platform and complete identity/authentication foundation as one
   inspectable transplant slice. Only changes needed to place, import, build, and execute the
   slice in isolation are allowed in this step.
3. Establish CleanForce-owned contract evidence for the selected generic capabilities. Expected
   behavior comes from this specification and the destination public contracts, never from output
   comparison with AuST.
4. Generalize names and contracts, move responsibilities to the destination topology, and replace
   application-owned assumptions with explicit ports.
5. Prune AuST product, branding, compatibility, deployment, provider, and fixture material once
   current dependency searches and direct CleanForce tests show that no retained generic path
   depends on it.

The existing scaffold may already approximate some of these actions. Implementation must map each
current file back to the sequence rather than declaring the sequence complete after the fact.

### 5.3 Transplant record

CleanForce keeps a concise transplant record containing the source repository, immutable source
revision, the private-unlicensed distribution posture, retained capability roots, and their CleanForce
destinations. It does not classify every file in the AuST repository or maintain exclusion proofs
for product areas that were never selected. Current CleanForce source, imports, public surfaces,
and built artifacts are the authority for what ships.

Historical per-path inventories may be discarded after the retained roots and distribution posture
are captured. They are not release inputs, test oracles, trusted baselines, or prerequisites for
deleting unrelated legacy material.

### 5.4 Product-neutrality rule

AuST product terms are forbidden in runtime packages, package metadata, public API identifiers,
generated outputs, examples, and ordinary user documentation. The source name may appear only in
this governing specification and in narrowly scoped provenance/transplant records. That allowance
cannot be used to retain product behavior under a historical label.

Automated scanning is necessary but insufficient. Structural checks must also reject product
package imports, copied product route registrations, source compatibility archives, and generic
wrappers whose implementation still requires an AuST domain.

Neutrality enforcement is risk-based, not combinatorial. The canonical checks scan the governed
runtime, public documentation, package metadata, and built distribution. The scanner has a small
direct test showing that a representative forbidden product dependency is rejected. CleanForce
does not maintain mutation suites for its scanner, certify its fixture battery, or test every
spelling, encoding, alias, suffix, or historical product term.

### 5.5 Provenance and licensing

The transplant record must identify the source repository, immutable revision, retained roots,
destinations, and the current private-unlicensed distribution posture. It must not imply a public
license or permission to redistribute. Generated output is never treated
as the source of truth; only artifacts that are genuinely generated and shipped need named inputs
and a drift check.

## 6. Architectural ownership and dependency direction

The repository has four ownership zones:

1. `backend_platform` owns reusable platform meaning and mechanisms.
2. `cleanforce_identity` owns generic identity and authentication meaning and depends only on
   Django and public `backend_platform` facades.
3. the example consumer owns Django project composition and demonstrates installation without
   receiving special runtime authority.
4. repository tooling owns verification of source, packaging, documentation, and workflow claims;
   it does not become a runtime dependency of consuming projects.

Dependency direction is:

```text
consumer project -> cleanforce_identity -> backend_platform -> Django/Python contracts
       |                    |                    |
       +---------- project-owned adapters ------+

repository verification -> all source and declared artifacts
runtime packages -X-> repository verification internals
```

The platform must not import `cleanforce_identity` or a consuming project. Identity may use only
documented platform facades, not compiler or adapter internals. A consuming project composes both
packages and provides external-effect adapters. Repository verification may inspect production
source, but production source must not import test judges, fixtures, repository paths, or CI
configuration.

## 7. Destination package topology

The following is the committed destination. Labels describe migration action and are not directory
names.

```text
CleanForce/
├── AGENTS.md                                           [agent entrypoint and guardrails]
├── pyproject.toml                                      [retain and harden]
├── README.md                                           [revise]
├── .pre-commit-config.yaml                             [revise]
├── .github/workflows/
│   └── ci.yml                                          [canonical CI authority]
├── backend/django/
│   ├── backend_platform/                               [retain/adapt public package]
│   │   ├── api/                                        [HTTP/API declarations and facade]
│   │   ├── application/                                [application composition contracts]
│   │   ├── authorization/                              [generic policy facts and decisions]
│   │   ├── compiler/                                   [runtime declaration compiler]
│   │   ├── execution/                                  [admission and invocation authority]
│   │   ├── http/                                       [transport contracts and adapter]
│   │   ├── persistence/                                [Django transaction/storage ports]
│   │   ├── audit/                                      [audit contracts and sinks]
│   │   ├── measurement/                                [measurement contracts and sinks]
│   │   ├── jobs/                                       [durable job runtime and handler ports]
│   │   ├── attachments/                                [artifact/conversion contracts]
│   │   ├── realtime/                                   [transport-neutral realtime contracts]
│   │   ├── integrations/                               [external integration contracts only]
│   │   ├── migrations/                                 [platform-owned schema]
│   │   └── facade.py or curated package exports        [stable public surface]
│   └── cleanforce_identity/                            [move from apps/identity]
│       ├── apps.py
│       ├── api.py                                      [optional route installer]
│       ├── facade.py                                   [stable identity surface]
│       ├── models.py
│       ├── migrations/
│       ├── contracts/
│       ├── authentication/                             [login/logout/reauth/recovery]
│       │   └── providers/                              [local and protocol adapters]
│       ├── sessions/
│       ├── users/
│       └── impersonation/
├── examples/django_consumer/
│   └── config/                                         [move current runnable config]
├── tests/
│   ├── unit/platform/
│   ├── unit/identity/
│   ├── integration/
│   ├── constitutional/
│   ├── packaging/
│   └── fixtures/invalid/                               [minimal analyzer fixtures]
├── scripts/
│   ├── check_platform.py                               [canonical lane runner]
│   ├── verify_composition.py                           [400-line release gate]
│   ├── verify_package_boundaries.py                    [dependency-direction gate]
│   ├── verify_product_neutrality.py                    [generic-source gate]
│   └── verify_distribution.py                          [clean-install consumer proof]
└── docs/
    ├── specs/cleanforce-platform-spec.md               [this authority]
    ├── architecture/backend-platform.md                [durable architecture guide]
    ├── authentication.md                               [public auth contract]
    ├── extension-points.md                             [project adapter contract]
    ├── authoring-guide.md                              [change placement and evidence selection]
    ├── contributor-workflow.md                         [local/CI workflow]
    ├── transplant-provenance.json                      [concise retained-source record]
    └── coding-guidelines/
        ├── composition-laws.md
        ├── domain-structure-laws.md
        └── architecture-enforcement.md
```

No empty runtime directory is created merely to match this tree. A listed responsibility is
created when populated by retained source or the current phase. The stable axes and package roots
are nevertheless committed: new capabilities enter as a named sibling beneath their owner rather
than as a generic `helpers`, `common`, `utils`, undifferentiated `services`, or project `apps`
bucket.

The current top-level `foundations` responsibilities must be reviewed and moved under the package
that owns them; a generic installable top-level package named `foundations` is not part of the
destination. The current `config` package becomes an example consumer and must not be shipped as
the consuming project's settings authority. The current identity package moves to the
collision-resistant `cleanforce_identity` package root. Compatibility shims are not part of the
accepted destination and should be deleted as soon as their callers move.

Each installable package and consumer-facing capability exposes a curated facade. Facades aggregate
contracts and operations; they do not implement policy, persistence, provider behavior, or workflow
branching. The direct package-boundary gate rejects cross-package private imports and runtime
imports from repository-only code. Internal capability ownership and dependency direction remain
code-review concerns unless a stable, unambiguous crossing is promoted into that gate; CleanForce
does not ban every sibling-module import merely to make the analyzer broader.

## 8. Generic versus project-owned boundary

### 8.1 CleanForce-owned

CleanForce owns:

- stable declaration, compilation, execution, transport, and error contracts;
- generic authorization facts, decisions, extension contracts, and denial behavior;
- platform operational models and migrations whose semantics are provider-independent;
- generic audit, measurement, jobs, attachments, and realtime ports plus any in-process defaults
  explicitly documented as defaults;
- a swappable Django user model or equally explicit identity model contract, its migrations, and
  identity projections;
- local credential hashing/verification, signed and expiring recovery, session claims,
  login/logout, reauthentication, and impersonation controls;
- provider-neutral SSO contracts and the optional SAML protocol implementation;
- small public test helpers where they materially reduce consumer setup, plus the repository's
  direct clean-install consumer fixture; and
- the repository's package, source, architecture, drift, and documentation verification system.

### 8.2 Consuming-project-owned

The consuming project owns:

- Django settings composition, installed application list, root URLs, middleware order, secret
  storage, host/origin policy, database choice, email backend, queue/broker, object storage,
  realtime server, and deployment;
- identity-provider vendor selection, account/tenant provisioning, credentials, certificates,
  endpoints, domains, callback URLs, logout policy, claim and group mapping, directory sync,
  provider health, and provider-specific recovery behavior;
- application roles, permissions, policy vocabulary, organization or tenancy business models,
  and mappings from those models into generic authorization facts;
- business-domain models, foreign keys, routes, operations, jobs, resources, and generated
  clients; and
- operational SLOs and infrastructure attestations that depend on the chosen deployment.

The generic authorization fact contract is intentionally small. CleanForce
owns authority, relationships, history, collection scope, and evidence
carriage. A consuming project owns the semantic vocabulary for its policies
and supplies those values as application facts; CleanForce does not define
fixed product categories such as classification, qualification, or workflow.

The example consumer supplies demonstrative values only. Runtime packages must not detect its
module name, repository location, settings, or test data to unlock behavior.

### 8.3 Extension contract requirements

Every external extension point must be a typed contract with:

- semantic inputs and outputs;
- sync/async and transaction posture;
- failure and timeout behavior;
- credential and secret ownership;
- whether absence disables a feature or selects a safe local default;
- configuration validation performed before the first effect;
- a small test adapter and direct contract tests where the extension carries security or effect
  semantics; and
- a stable import path from a public facade.

String import paths may be supported as a Django configuration mechanism, but the resolved object
must be validated against the contract. An importable callable is not proof that the adapter is
semantically valid.

## 9. Authentication boundary

The generic identity package must be usable without SSO. Its mandatory core is:

- normalized unique login identity;
- Django-compatible password hashing and validation;
- constant-posture credential denial that does not disclose account existence;
- signed, expiring, single-use password recovery tied to current credential state;
- configurable delivery through a project-owned email adapter/backend;
- browser session creation, rotation, expiration, logout, and stable authenticated claims;
- return-target validation against project-owned policy;
- CSRF-protected browser mutations, with signed and session-correlated protocol
  validation for cross-site SAML callbacks;
- reauthentication challenges with expiry and cancellation;
- auditable, explicitly authorized impersonation with actor and subject identities preserved;
- inactive/deleted-user denial and session invalidation behavior; and
- stable projections that do not expose credential material.

The platform may ship a generic SAML protocol extra. It owns strict protocol-library configuration,
the validated-response/error boundary, metadata generation, and conversion into provider-neutral
external claims. The protocol library owns XML and cryptographic validation. The
consuming project owns the identity provider, trust establishment, certificates, endpoints,
domains, attribute names, claim mapping, provisioning policy, directory synchronization, and
deployment routing. No provider is contacted and no SSO route becomes operational when the
provider is disabled or incomplete.

Provider extension points must cover at least:

- external credential verification when local passwords are not authoritative;
- external claim-to-identity mapping;
- user lookup/provisioning policy;
- directory reading/synchronization;
- recovery dispatch and completion;
- login and logout return-target policy; and
- audit emission for provider and impersonation events.

OIDC or another protocol may implement the same provider contracts later, but it must not be
advertised as supported merely because an enum value or placeholder exists. Each advertised
protocol requires its own contract, proportionate security tests, and public documentation.

Authentication establishes identity and session facts. It does not own product permissions.
Authorization consumes authenticated facts plus project-supplied policy vocabulary. Organization,
company, group, and application-link models copied from AuST are not automatically generic; they
remain excluded unless implementation proves a provider-independent authentication need and this
specification is revised to assign ownership. A consuming project may expose tenant or membership
facts through adapters without moving its business models into the identity package.

## 10. Direct architecture enforcement

CleanForce enforces architecture with ordinary repository tooling and ordinary review. It does not
build a certification system around its tests or require tests that prove other tests are
sensitive. The governing rule, the implementation that enforces it, and the CI command that runs
it must be directly inspectable.

The required release gates are:

- Ruff formatting and linting over the declared Python roots;
- configured type checking over stable public contract and diagnostic value modules, where
  annotations are an enforceable interface rather than a guess about dynamic framework internals;
- package and public-facade dependency checks;
- closed-world API route checks that reject executable operations without a platform declaration
  and keep the governed route graph generatable as OpenAPI;
- product/source neutrality over shipped source, public documentation, metadata, and artifacts;
- the 400-line handwritten executable-source limit;
- Django system checks and migration drift;
- direct runtime, integration, and security tests for behavior CleanForce promises;
- wheel/sdist inspection and one clean external-consumer installation; and
- drift checks only for artifacts that CleanForce actually declares as generated.

A nontrivial custom analyzer should have a small direct test containing a valid example and one
representative invalid example. A regression receives a test when recurrence is plausible and the
test protects the behavior directly. That is enough. CleanForce does not require:

- an architecture-enforcement matrix or per-family evidence manifests;
- proof nodes, aggregate proof records, certification issuers, or evidence receipts;
- mutation tests of test runners, fixtures, CI configuration, or proof artifacts;
- tests that counterfeit, certify, fingerprint, or reconcile other tests;
- a machine ledger that decides whether reviewer judgment is valid; or
- exhaustive negative variants that exercise the same parser and consequence.

Independent `qa-loop`, `qa-tests`, and `code-quality-qa` reviewers inspect the final implementation,
its direct tests, effective configuration, and CI commands. Reviewer judgment determines whether
the evidence is proportionate to the actual risk. Material findings are fixed in production or in
the direct test that protects the contract; they do not create a second proof system.

### 10.1 Composition limits and advisory budgets

Every handwritten executable source file in runtime packages, examples, tests, fixtures, and
repository tooling must contain no more than 400 physical lines at release. This limit is
non-negotiable: temporary migration work may contain an oversized copied file, but it cannot make
`full` or `release` eligible while the file remains oversized. Generated status
cannot be used to hide handwritten source.

Function length, argument count, local authoring time, static-lane time, and semantic-compile time
are review signals, not release gates. A numeric target becomes blocking only through an approved
spec revision that names the user or operator guarantee it protects.

Container and deployment enforcement is deliberately absent from the required platform gates.
CleanForce may verify that its wheel is installable and that optional adapters are honest; it may
not require a consuming project's container, cloud, branch environment, identity provider, or
deployment topology. A future CleanForce-owned deployment artifact would require its own approved
specification and rule family.

## 11. Release validation

The decisive acceptance world is a clean consumer project created outside the repository source
tree and installed only from the just-built wheel and declared dependencies.

The release test must establish all of the following directly:

1. The consumer migrates a fresh supported database and starts Django checks without importing the
   checkout, example config, repository tests, or undeclared dependencies.
2. With no identity-provider configuration, no provider is contacted; a local user can authenticate,
   receive a signed recovery token through a fake mail backend, use it once, establish/rotate a
   session, reauthenticate, log out, and be denied after deactivation.
3. A test provider adapter supplied only by the consumer can map externally validated claims.
   Strict SAML settings require signed assertions, and protocol-library errors, invalid
   configuration, unsafe returns, and a disabled provider are rejected before session or
   provisioning effects. IdP-specific signed-response integration remains consumer-owned.
4. Impersonation preserves actor and subject, requires explicit authority, emits an audit event,
   expires/ends, and cannot be forged by session mutation.
5. A minimal consumer domain composes through public platform facades, exercises one authorized
   operation and one denied operation, and does not import private topology.
6. Declared generated outputs are current with their canonical inputs.
7. The built distribution contains only intended package data and no source-product package,
   credential, checkout dependency, cache, or build residue.

Direct observations include HTTP/session state, database state, audit records, adapter call
records, installed wheel contents, and process exit status. A security- or authority-relevant test
must not use the same mutable object both to perform and to judge an effect.

The clean consumer is a release-level test, not the default harness for every local rule or
change. A change that cannot affect packaging, dependencies, migrations, runtime composition,
public documentation examples, or artifact contents does not need to rebuild the hostile consumer
world during development. The release lane runs the decisive world once against the exact candidate
artifact and declared support cells.

Test selection follows causal risk. Mechanics use focused local tests and package claims use clean
installation. The platform must not multiply tests across equivalent spellings, aliases, suffixes,
AST forms, or consumer worlds that exercise the same behavior.

The release test protects against the plausible dishonest result: a package that works only from
the checkout, carries source-product assumptions behind renamed facades, or advertises configurable
SSO while directly depending on one provider.

## 12. CI and developer workflow

`scripts/check_platform.py` is the canonical entry point for humans, agents, pre-commit, and CI. It
exposes three named lanes:

- `fast`: formatting, linting, and cheap package-boundary and neutrality checks;
- `full`: full-tree static checks, Django checks, migration drift, direct unit/integration tests,
  and applicable generated-artifact drift; and
- `release`: `full` plus wheel/sdist build, content inspection, clean dependency installation,
  external consumer validation, and the declared supported-version cell.

Commands return ordinary process exit codes and show enough tool output to diagnose a failure.
Timing observations are optional and arbitrary timing ceilings are not correctness failures.

Pre-commit runs formatting/linting and cheap checks. Developers run `full` for a coherent completed
review batch and `release` before creating a private candidate artifact; each small repair needs
only focused affected tests.
CI uses the same commands, not hand-maintained approximations. External workflow actions are
commit-pinned and default permissions are read-only.

CI has no deployment or publication job in this effort. Any separately approved future publication
workflow must publish the exact artifact validated by `release`.

## 13. Documentation obligations

Implementation must deliver and verify these durable documents:

- `README.md`, for installation, supported versions, minimal consumer setup, canonical checks, and
  links to deeper authorities;
- `AGENTS.md` and `docs/authoring-guide.md`, for the shortest correct route from a fresh clone to
  change placement, repository boundaries, and proportionate verification;
- `docs/architecture/backend-platform.md`, for package ownership, composition roots, dependency
  direction, public facades, effects, and extension boundaries;
- `docs/authentication.md`, for local login, recovery, session lifecycle, reauthentication,
  impersonation, provider-disabled behavior, SAML opt-in, security failures, and project duties;
- `docs/extension-points.md`, for every adapter contract, configuration method, failure posture,
  sync/async semantics, and contract-test invocation;
- `docs/contributor-workflow.md`, for fast/full/release lanes, diagnostics, generated artifacts,
  exceptions, and clean-install testing;
- `docs/coding-guidelines/composition-laws.md` and `domain-structure-laws.md`, generalized from the
  source laws with CleanForce paths and no product-specific topology;
- `docs/coding-guidelines/architecture-enforcement.md`, explaining the direct release gates,
  proportional test policy, and reviewer responsibility; and
- `docs/transplant-provenance.json`, for source revision, retained roots, destinations, and
  licensing notes.

Examples are executable acceptance surfaces. Documentation checks resolve referenced settings,
imports, commands, routes, extras, and anchors against the built wheel and real repository tools.
Superseded scaffold documents are revised or removed; implementation must not leave competing
descriptions of authentication or package ownership.

## 14. Migration phases

### Phase 0: Record greenfield provenance

What becomes true: CleanForce records where the retained foundation came from without treating the
source repository as a behavioral baseline or ongoing authority.

Required work and evidence:

- record the immutable source revision, retained capability roots, destinations, and current
  private-unlicensed distribution posture;
- identify cache/build residue without treating it as source;
- record known provider and deployment assumptions that must be removed; and
- freeze the initial support scope and record compatibility checks as deferred; Phase 3 owns
  dependency, source-compile, wheel, and consumer validation before the scope expands.

Phase 0 freezes the declared support scope but does not claim compatibility validation has passed.
The next phase may use the retained-root record for transplant context; no generated judge,
certification flag, trust-root ceremony, or per-file exclusion inventory is required.

### Phase 1: Copy the complete generic foundation

What becomes true: one causally complete generic platform and identity/auth slice exists in
CleanForce and satisfies its first destination-owned capability contracts without early feature
pruning.

Required work and evidence:

- copy the causally required platform runtime, identity/auth, migrations, compiler, direct tests,
  and repository checks selected by the retained capability record;
- preserve the selected implementation long enough to identify its causal dependencies, while
  testing only CleanForce-owned contracts and specified acceptance outcomes;
- adapt only repository paths/imports/build composition needed for isolation; and
- verify the copied slice has no runtime import from the source repository.

Phase 1 has no behavioral baseline, golden output, or differential oracle. AuST tests may inform
capability discovery, but they are not copied wholesale and cannot determine whether CleanForce is
correct. Contract evidence must contain literal destination expectations and must execute without
importing or invoking the AuST checkout.

The concise transplant record is historical context, not a live-target hash authority. Phase 1 is
closed by destination-owned imports and direct contract tests, not generated closure artifacts or
registered evidence selectors.

This phase may temporarily contain source-specific material, but it may not produce a validated
private release artifact or claim product neutrality. Phase 2 deletes it directly.

### Phase 2: Generalize and prune

What becomes true: CleanForce owns the semantics and no retained ordinary path depends on AuST
product, provider, compatibility, or deployment assumptions.

Required work and evidence:

- move packages to the destination roots and establish facades/import direction;
- rename generic concepts semantically rather than cosmetically;
- replace provider and project behavior with typed extension contracts;
- remove product packages, source routes/schemas/baselines/fixtures, branding, compatibility
  archives, provider setup, secrets, domains, and deployment machinery;
- remove organization/company/group/application models unless separately justified under the auth
  boundary; and
- run current-tree dependency and neutrality checks over the retained destination.

The next phase may trust the generic/project-owned boundary.

### Phase 3: Prove package and authentication completeness

What becomes true: the built distribution is usable by an external consumer and the generic auth
boundary is complete.

Required work and evidence:

- complete local auth, recovery, session, reauth, impersonation, and optional SAML boundary tests;
- validate migrations and package data from a wheel-only install;
- prove provider-disabled and injected-adapter worlds; and
- validate the frozen Python 3.13/Django 5.2.x support cell before adding any other version;
- expose public facades and executable documentation examples.

The next phase may trust installability and authentication behavior.

### Phase 4: Simplify and enforce repository architecture

What becomes true: the repository has a small, understandable set of architecture and quality
gates that run locally and in CI without a certification layer around them.

Required work and evidence:

- retain and generalize only direct composition, topology, neutrality, package-boundary, migration,
  generated-artifact, and static-tool checks that protect a current CleanForce guarantee;
- delete certification issuers, evidence ledgers, enforcement matrices, test-of-test fixtures,
  mutation batteries for test machinery, causal proof planners, and inherited source judges;
- keep a small valid/invalid test for each nontrivial custom analyzer and direct tests for runtime
  and security contracts;
- enforce the 400-line executable-source limit as a non-waivable release condition while keeping
  function and timing budgets advisory; and
- make `fast`, `full`, and `release` readable command compositions rather than proof aggregators.

The next phase may trust the ordinary CI result plus the three independent QA reviews.

### Phase 5: Private release-candidate closure

What becomes true: the clean consumer test passes, documentation is current, and one artifact is
validated for authorized private use. This phase does not authorize public distribution.

Required work and evidence:

- run the clean consumer world once against the candidate artifact and declared support cell;
- regenerate and compare all declared artifacts;
- inspect wheel/sdist contents and dependency metadata;
- verify product-source non-inclusion in runtime and artifacts; and
- retain the ordinary CI logs and reviewer approvals for the release change.

No deployment choice or product feature is needed to complete this phase.

## 15. Exceptions

CleanForce does not maintain a machine-readable proof-debt or exception-certification system.
Temporary deviations are documented next to the affected rule or in an ordinary tracked issue
with an owner and removal condition. Reviewers decide whether the deviation is acceptable for the
current development slice. Release gates remain release gates and are fixed instead of waived.

Function length, argument count, and timing advisories require no exceptions. An oversized copied
file may exist while a migration batch is actively splitting it, but `full`, `release`, and
acceptance remain red until every handwritten executable file is at most 400 physical lines.

The following are non-waivable for release in this effort:

- inclusion of AuST product/application code or provider credentials;
- runtime dependence on AuST packages, projects, fixtures, or deployment infrastructure;
- any handwritten executable source file over 400 physical lines;
- a provider enabled with incomplete trust configuration;
- a wheel that requires the source checkout or example project; and
- disabled or bypassed required static, migration, runtime, or packaging gates.

## 16. Acceptance criteria

The platform effort is accepted only when all of the following are true:

1. The concise transplant record identifies the immutable source revision, retained roots,
   destinations, and the private-unlicensed distribution posture without implying a public license
   or redistribution permission.
2. No AuST product/application code, PM-board or other business domain, branding, provider setup,
   product compatibility artifact, credential, domain, or deployment assumption is present in a
   CleanForce runtime package or public product surface.
3. `backend_platform` and `cleanforce_identity` are packaged from their destination roots, expose
   curated public facades, and obey the declared dependency direction.
4. The runnable example is a normal external consumer and the built wheel works without checkout
   imports, undeclared dependencies, generated residue, or special settings authority.
5. Local authentication is complete and secure according to Section 9; provider-disabled behavior
   is inert; the optional SAML adapter works only through consumer-owned trust and mapping
   configuration.
6. Project identity-provider wiring, credentials, domains, claim mappings, vendor provisioning,
   database/infrastructure choices, and deployment remain outside the reusable packages.
7. Generic platform capabilities retained by CleanForce have public contracts,
   honest owners, tests appropriate to their boundary, and no hidden product dependency.
8. Every executable route on the governed API has one platform declaration and appears in the
   OpenAPI document generated from that same API; undeclared API operations fail materialization.
9. The direct release gates in Section 10 run through the canonical local and CI commands.
10. Applicable format, lint, type, Django system, migration drift, unit, integration,
   constitutional, packaging, and release checks pass in their declared supported
   environments. No test layer or version cell exists merely to increase test count or certify
   another test.
11. Declared generated outputs are reproducible from named canonical inputs and drift is detected.
12. Required documentation exists, has one authority per subject, and executable examples are
    exercised by the ordinary tests or clean consumer rather than a separate documentation judge.
13. No handwritten executable source file exceeds 400 physical lines.
14. No rule in this effort requires foreign-key-less cross-domain references.
15. The repository contains no committed caches, bytecode, local databases, build directories,
    distributions, editable-install metadata, credentials, or other generated development residue.

Passing inherited scaffold tests or building a wheel once does not satisfy these criteria. The
direct CleanForce contract tests, repository gates, clean consumer test, and independent reviews
must all cover the final implementation.

## 17. Successor handoff

After acceptance, consuming projects may add business domains, provider adapters, policy
vocabulary, and deployment composition without moving or weakening the platform and identity
facades. A new protocol, deployment product, compatibility promise, or platform-owned tenancy
model requires its own specification because it changes ownership or proof obligations.

The immediate implementation plan follows this destination tree and current CleanForce contracts.
Legacy source-specific files and bureaucratic certification machinery should be deleted as soon as
current dependency inspection shows they are not required by a retained runtime capability.
