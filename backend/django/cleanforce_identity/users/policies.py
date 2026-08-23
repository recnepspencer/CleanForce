from __future__ import annotations

from django.http import HttpRequest

from cleanforce_identity.impersonation.facade import (
    apply_impersonation_to_identity,
    read_actor_identity,
)
from cleanforce_identity.users.contracts import ActiveIdentityRecord


def require_identity(request: HttpRequest) -> ActiveIdentityRecord:
    actor_identity = read_actor_identity(request)
    return apply_impersonation_to_identity(request, actor_identity)
