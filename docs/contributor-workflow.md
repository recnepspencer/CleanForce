# Contributor workflow

CleanForce changes are judged against the reusable platform specification and
public contracts, not against source-product behavior.

From a fresh clone, create and activate an environment, then install the editable package with its
development and optional integration dependencies:

```bash
python -m venv .venv
# Activate .venv using the normal command for the current shell.
python -m pip install -e ".[all,dev]"
python scripts/check_platform.py fast
```

An agent may invoke the environment's Python directly instead of activating it. Install the
pre-commit hook with `python -m pre_commit install` when using it as a local Git checkout.

Use focused tests while editing. The canonical lanes are:

```bash
python scripts/check_platform.py fast
python scripts/check_platform.py full
python scripts/check_platform.py release
```

- `fast` runs formatting, linting, package-boundary, and product-neutrality checks.
- `full` adds the 400-line limit, contract-layer type checking, Django checks, migration drift,
  and the direct test suite.
- `release` builds and inspects the wheel and source distribution, then runs the clean
  external-consumer check from the wheel. That consumer proves the base install first, then installs
  the optional SAML extra from the same wheel and exercises its strict configuration boundary.

## Generated artifacts

The repository currently declares no checked-in generated output. Django migration drift is the
only applicable repository drift check. The compiled-HTTP artifact management command belongs to
installing projects that choose to generate and commit their own OpenAPI or TypeScript output; it
does not make a `generated/` directory part of CleanForce. Add a drift command to `full` only in
the same change that introduces a real CleanForce-owned generated artifact and names its canonical
input. The ordinary documented API uses `generate_platform_openapi`; its route graph rejects
executable operations that bypass the platform endpoint declarations.

## Release evidence

The release lane is the artifact authority. Synthetic wheel tests stay intentionally small: one
valid artifact and representative failures protect the inspector, while the actual built wheel,
sdist, and isolated consumer establish the release claim. Build output, caches, virtual
environments, and editable metadata remain ignored local residue and are never committed.

## Private distribution posture

The repository is intentionally private and unlicensed. The `release` lane validates an artifact
for authorized private use; it does not upload to PyPI or another public registry and does not
grant redistribution permission. Public distribution is outside the current platform scope. It
requires a separately approved change that establishes the license, attribution, package metadata,
and publication workflow before any upload occurs.

Do not add tests whose only purpose is to certify another test, fixture,
reviewer, CI command, or evidence artifact. Custom repository analyzers need a
small valid case and one representative invalid case. Runtime and security
promises are tested at their real behavior boundary. Independent QA reviewers
judge whether that evidence is proportionate.

Keep application business domains, provider credentials, SSO trust and claim
mapping, infrastructure, and deployment outside the reusable packages.
Transplant provenance is historical context only and is not part of the
development loop.

For change placement and evidence selection, use the [authoring guide](authoring-guide.md).
