# CleanForce agent guide

CleanForce is a private, unlicensed Django platform package. Work from the current repository and
its tests; the source repository is transplant provenance only and is never a runtime dependency,
compatibility target, or behavioral oracle.

## Start here

1. Read [README.md](README.md) for the package boundary and supported versions.
2. Read [docs/authoring-guide.md](docs/authoring-guide.md) before changing runtime code.
3. Use [docs/specs/cleanforce-platform-spec.md](docs/specs/cleanforce-platform-spec.md) when a change
   affects ownership, public contracts, authentication modes, or release guarantees.
4. Run `python scripts/check_platform.py fast` before broadening a change.

## Ownership

- `backend_platform` owns reusable platform mechanisms and contracts.
- `cleanforce_identity` owns generic identity and authentication.
- consuming projects own business domains, settings, URLs, authorization vocabulary, SSO trust,
  claim mapping, credentials, infrastructure, and deployment.
- `examples/django_consumer` demonstrates composition; it is not package configuration authority.
- public imports come from the nearest package facade. Do not make consumers depend on private
  implementation modules.
- API routes are declared through `backend_platform.api` endpoint helpers. Raw Ninja route
  registration is rejected when the governed API materializes.

If a feature requires a product domain, organization model, provider choice, deployment topology,
or source-repository behavior, it does not belong in CleanForce.

## Change rules

- Preserve the dependency direction described in
  [docs/architecture/backend-platform.md](docs/architecture/backend-platform.md).
- Keep every handwritten executable source file at or below 400 physical lines.
- Test promised behavior at its real boundary. Do not add tests that certify tests, fixtures,
  reviewers, CI commands, or evidence records.
- Give a nontrivial custom analyzer one small valid case and one representative invalid case.
- Treat function size and elapsed time as review signals, not arbitrary pass/fail budgets.
- Add generated-output drift enforcement only when CleanForce actually commits that output.
- Do not add source-product code, compatibility shims, licensing claims, public publication jobs,
  credentials, caches, local databases, or build output.

## Verification

- Focused test while editing.
- `python scripts/check_platform.py fast` for formatting, lint, boundaries, and neutrality.
- `python scripts/check_platform.py full` for a coherent completed change.
- `python scripts/check_platform.py release` when packaging, dependencies, migrations, public
  examples, or artifact contents can change, and before a private release artifact is accepted.

Fix the responsible source or direct test when a required gate fails. Do not waive a gate or build
a second proof system around it.
