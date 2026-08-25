# Authentication

The identity package provides a local credential path that produces signed
Django session claims and identity projections.

Local password login, recovery, sessions, reauthentication, and logout form
the complete consumer path.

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
token from browser clients.

Reauthentication verifies the user's local password against a session-bound
challenge.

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
stable error codes; credential material is never returned.

## Impersonation

CleanForce owns signed, expiring impersonation sessions, fresh
reauthentication, self-target and inactive-target guards, actor/subject
provenance, and lifecycle audit records. The consuming project owns the
permission decision through `IDENTITY_IMPERSONATION_AUTHORIZER`. Impersonation
is disabled when that setting is absent; Django staff and superuser fields do
not grant it. See the extension-point contract for the adapter shape.
