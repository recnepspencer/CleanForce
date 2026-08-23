"""Django configuration checks for consumer-owned identity extension points."""

from __future__ import annotations

from django.core.checks import Error, register
from django.core.exceptions import ImproperlyConfigured

from cleanforce_identity.impersonation.authorization import (
    SETTING_NAME,
    resolve_impersonation_authorizer,
)


@register()
def check_impersonation_authorizer(**_kwargs: object) -> list[Error]:
    try:
        resolve_impersonation_authorizer()
    except ImproperlyConfigured as exc:
        return [
            Error(
                str(exc),
                id="cleanforce_identity.E004",
                hint=(
                    f"Configure {SETTING_NAME} with an adapter implementing the public "
                    "ImpersonationAuthorizationAdapter contract."
                ),
            )
        ]
    return []


__all__ = ["check_impersonation_authorizer"]
