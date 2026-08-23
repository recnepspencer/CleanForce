from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from backend_platform.api import define_resource_endpoint
from django.views.decorators.csrf import csrf_protect
from ninja import Router

from cleanforce_identity.impersonation.controllers import ImpersonationSessionController

router = Router(tags=["identity.impersonation"])


def _csrf_protected(endpoint: Callable[..., Any]) -> Callable[..., Any]:
    protected_endpoint = csrf_protect(endpoint)

    @wraps(endpoint)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return protected_endpoint(*args, **kwargs)

    return wrapper


def _csrf_protect_controller_action(controller):
    """Protect Ninja's generated request-binding endpoint with Django CSRF."""
    controller._endpoint = _csrf_protected(controller._endpoint)
    return controller


define_resource_endpoint(
    router,
    method="get",
    path="/auth/impersonation",
    controller=ImpersonationSessionController.show,
)
define_resource_endpoint(
    router,
    method="post",
    path="/auth/impersonation",
    controller=_csrf_protect_controller_action(ImpersonationSessionController.create),
)
define_resource_endpoint(
    router,
    method="delete",
    path="/auth/impersonation",
    controller=_csrf_protect_controller_action(ImpersonationSessionController.destroy),
)


__all__ = ["router"]
