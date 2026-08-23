# Install CleanForce

## What this installs

CleanForce provides two reusable Django applications: `backend_platform` for platform runtime
capabilities and `cleanforce_identity` for local identity and authentication. Your project remains
the authority for settings, URLs, business domains, authorization vocabulary, infrastructure, and
deployment.

The current support cell is Python 3.13 with Django 5.2.x.

## Install the package

Access to the private repository is required. Clone it and install from the
checkout:

```bash
gh repo clone recnepspencer/CleanForce
cd CleanForce
python -m pip install .
```

The base package includes local password authentication, recovery, sessions, reauthentication,
and impersonation contracts. SAML is optional:

```bash
python -m pip install ".[saml]"
```

Installing the SAML extra does not configure or contact an identity provider.

## Configure Django

Add both applications and keep Django's session and CSRF middleware enabled:

```python
INSTALLED_APPS = [
    # Your normal Django applications...
    "backend_platform.apps.BackendPlatformConfig",
    "cleanforce_identity.apps.CleanForceIdentityConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "backend_platform.middleware.api_key_authentication.ApiKeyAuthenticationMiddleware",
    # Your remaining middleware...
]

PLATFORM_DEFAULT_RETURN_URL = "/"
IDENTITY_PROVIDER_RUNTIME_MODE = "disabled"
```

Use a normal production `SECRET_KEY`, database, cache, email backend, and cookie policy. CleanForce
does not select those for the consuming project.

## Compose URLs

Create the API through the public facade and mount the identity router:

```python
from backend_platform.api import create_api
from cleanforce_identity.api import router as identity_router
from django.urls import include, path

api = create_api(title="My service", version="1.0")
api.add_router("", identity_router)

urlpatterns = [
    path("", include("backend_platform.urls")),
    path("api/", api.urls),
]
```

Add consumer-owned domain routers to this same API. Do not import private platform modules or copy
the example project's settings into the package.

All routes on this governed API must be registered through the public CleanForce endpoint helpers.
Raw Ninja decorators and `add_api_operation()` calls are rejected when the API materializes. Generate
the complete OpenAPI document at any time with:

```bash
python manage.py generate_platform_openapi --output generated/openapi.json
```

Use `--check` in the consuming project's drift lane only when that project commits the document.
Ordinary non-API Django URLs are outside the OpenAPI contract.

## Migrate and check

```bash
python manage.py migrate
python manage.py check --fail-level WARNING
```

Create local users through `PlatformUser.objects.create_user(email, password)`. The local auth
routes are mounted below `/api/auth/`; see [Authentication](authentication.md) for the request
flows and security behavior.

## Current limits

- Python versions other than 3.13 and Django versions outside 5.2.x are not currently declared.
- SSO trust, certificates, claim mapping, provisioning, and provider routing are consumer-owned.
- PostgreSQL, object storage, conversion, realtime, and deployment choices are optional consumer
  integrations, not installation defaults.
- The repository is intentionally private and unlicensed. No public license or redistribution
  permission is granted.
- The release lane validates private artifacts for authorized use; it does not publish the package
  or make it eligible for public distribution.

## Related docs

- [Backend platform architecture](architecture/backend-platform.md)
- [Authentication](authentication.md)
- [Extension points](extension-points.md)
- [Contributor workflow](contributor-workflow.md)
