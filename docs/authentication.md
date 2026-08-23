# Authentication

The identity package provides a local credential path and an optional SAML
path. They converge on the same signed Django session claims and identity
projections.

The base wheel is usable without the optional SAML extra. Local password login,
recovery, sessions, reauthentication, and logout are the default consumer path;
provider-specific trust and SSO wiring remain application-owned.

## Local password flow

Create users with `PlatformUser.objects.create_user(email, password)` or use
the platform's user factory. Sign in with:

```http
POST /api/auth/password-login
Content-Type: application/json

{"email":"person@example.com","password":"a sufficiently long password"}
```

Password recovery uses a signed, expiring nonce backed by a transactional
single-use record. The URL never contains the password hash, and any credential
change invalidates outstanding tokens. Expiry follows
`PLATFORM_PASSWORD_RESET_TIMEOUT`; delivery uses Django's configured
`EMAIL_BACKEND`.

Browser session mutations use POST and require Django CSRF protection. Keep
`SessionMiddleware` and `CsrfViewMiddleware` enabled and send the normal CSRF
token from browser clients. The SAML ACS is the protocol exception: it accepts
the identity provider's cross-site POST, then requires a valid signed assertion
correlated to the login request stored in the browser session.

Reauthentication for local users verifies the same local password and does not
contact an external identity provider.

The reusable package does not launch an external-provider reauthentication
flow. A consuming project that needs one owns that flow and its provider
composition.

## Mounted routes

Mounting `cleanforce_identity.api.router` exposes these routes beneath the consumer's API prefix:

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/auth/password-login` | Establish a local authenticated session. |
| `POST` | `/auth/password-reset-request` | Dispatch a recovery token without disclosing account existence. |
| `POST` | `/auth/password-reset-complete` | Consume the token and replace the credential once. |
| `POST` | `/auth/reauth/start` | Create a session-bound reauthentication challenge. |
| `GET` | `/auth/reauth/status` | Read one challenge by `challenge_id`. |
| `POST` | `/auth/reauth/verify-password` | Verify a local password against the challenge. |
| `POST` | `/auth/reauth/cancel` | Cancel a challenge. |
| `POST` | `/auth/logout` | End the local browser session. |
| `POST` | `/auth/login` | Begin optional provider login. |
| `POST` | `/auth/saml/acs` | Receive the cross-site, request-correlated SAML response. |
| `POST` | `/auth/saml/sls` | Process optional provider logout. |
| `GET` | `/auth/saml/metadata` | Return service-provider metadata. |
| `POST` | `/auth/impersonation` | Begin an authorized impersonation session. |
| `GET` | `/auth/impersonation` | Read the active impersonation session. |
| `DELETE` | `/auth/impersonation` | End the active impersonation session. |

The API prefix is consumer-owned; the installation example mounts it at `/api`.

## Local settings and failures

- `PLATFORM_PUBLIC_BASE_URL` and `PLATFORM_PASSWORD_RESET_URL` form recovery links.
- `PLATFORM_PASSWORD_RESET_TIMEOUT` controls recovery-token lifetime in seconds.
- `PLATFORM_DEFAULT_RETURN_URL` is the safe login/logout fallback.
- `PLATFORM_ALLOWED_RETURN_ORIGINS` permits explicitly trusted absolute return origins; relative
  local paths remain preferred.
- Django's `SESSION_COOKIE_AGE`, cookie security settings, `SECRET_KEY`, password validators, and
  `EMAIL_BACKEND` remain normal consumer settings.

Invalid credentials, unknown users, and inactive users share a non-enumerating denial posture.
Malformed or expired recovery and reauthentication artifacts fail without establishing identity.
Deactivation invalidates effective use of an existing platform session. Client-safe failures use
stable error codes; protocol-library details and credential material are never returned.

## Impersonation

CleanForce owns signed, expiring impersonation sessions, fresh
reauthentication, self-target and inactive-target guards, actor/subject
provenance, and lifecycle audit records. The consuming project owns the
permission decision through `IDENTITY_IMPERSONATION_AUTHORIZER`. Impersonation
is disabled when that setting is absent; Django staff and superuser fields do
not grant it. See the extension-point contract for the adapter shape.

## Optional SAML protocol

Install the extra and provide the application-owned values in the deployment
environment:

```bash
python -m pip install "cleanforce-backend-platform[saml]"
```

The relevant settings are prefixed with `IDENTITY_PROVIDER_` and
`IDENTITY_PROVIDER_SAML_`. CleanForce configures the optional protocol library
in strict mode, requires signed assertions, and rejects its validation errors
before identity effects. The consuming project chooses the provider, establishes trust, supplies
certificates, maps claims through its typed `IDENTITY_PROVIDER_ADAPTER`,
resolves those claims to an existing local user, and owns provisioning,
organizations, roles, directories, and deployment routing.
CleanForce does not contain a directory reader or organization reconciler.

No provider is contacted when the runtime mode is `disabled`, which is the
default scaffold configuration.

When SAML runtime mode is enabled, the consuming project must configure
`IDENTITY_PROVIDER_ADAPTER` with both `map_claims()` and `resolve_identity()`.
CleanForce does not create, reactivate, or relink a local user as a side effect
of provider login.

The enabled SAML boundary requires `IDENTITY_PROVIDER_ADAPTER`, a public base URL, service-provider
entity ID, identity-provider entity ID and SSO URL, and the identity-provider signing certificate.
Optional SLO additionally requires the project-owned logout endpoint and any signing material its
trust policy demands. Missing or malformed trust fails before session creation, user provisioning,
or claim mapping. The package never reads provider credentials from repository files.
