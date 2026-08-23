# CleanForce Backend Platform

CleanForce is a reusable Django backend platform with a generic identity and
authentication package. Consumer projects own their Django composition,
business domains, authorization vocabulary, provider choice, SSO trust,
credentials, claim mapping, infrastructure, and deployment.

The repository is intentionally private and unlicensed. No public license or
redistribution permission is granted. The implementation is governed by
[the platform specification](docs/specs/cleanforce-platform-spec.md). The source
repository is recorded only as transplant provenance; it is not a runtime
dependency, behavioral baseline, compatibility target, or test oracle.

## Install

The current support cell is Python 3.13 with Django 5.2.x:

Access to the private GitHub repository is required:

```bash
gh repo clone recnepspencer/CleanForce
cd CleanForce
python -m pip install .
```

Install the optional SAML protocol adapter from the same checkout with
`python -m pip install ".[saml]"`.

Then add `backend_platform.apps.BackendPlatformConfig` and
`cleanforce_identity.apps.CleanForceIdentityConfig` to `INSTALLED_APPS`, mount a consumer-owned API
with `backend_platform.api.create_api`, and run `python manage.py migrate`. See the
[installation guide](https://github.com/recnepspencer/CleanForce/blob/main/docs/installation.md)
for the minimal settings, middleware, and URL setup.

## Development checks

Use the fast lane while editing:

```bash
python scripts/check_platform.py fast
```

Run the complete direct test and static-check set for a coherent change:

```bash
python scripts/check_platform.py full
```

Before creating a private release artifact, build the package and exercise a
clean external Django consumer from the wheel:

```bash
python scripts/check_platform.py release
```

The release lane validates a private artifact; it does not publish to a package
registry or grant permission to distribute the code. It runs formatting,
linting, stable-contract type checking, package boundaries,
product neutrality, the 400-line source limit, Django checks, migration drift,
direct tests, distribution inspection, and a clean wheel-only consumer. The consumer first proves
that the base wheel works without the optional protocol dependency, then installs the `[saml]`
extra from that same wheel and checks strict consumer-owned SAML configuration. The lane does not
produce proof ledgers or certify its own tests; independent reviewers judge whether the direct
evidence is adequate for the change.

## Boundary intent

`backend_platform` owns reusable platform contracts and mechanisms.
`cleanforce_identity` owns local identity, credentials, recovery, sessions,
reauthentication, impersonation, and optional provider protocol mechanics.
Installing projects compose both packages through public facades and provide
external-effect adapters.

See [the architecture guide](docs/architecture/backend-platform.md),
[authentication contract](docs/authentication.md), and [extension points](docs/extension-points.md).

Agents and contributors should start with [AGENTS.md](AGENTS.md) and the compact
[authoring guide](docs/authoring-guide.md).
