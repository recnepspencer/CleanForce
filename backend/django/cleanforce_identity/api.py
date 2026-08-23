from __future__ import annotations

from ninja import Router

from cleanforce_identity.authentication.api import router as authentication_router
from cleanforce_identity.impersonation.api import router as impersonation_router

router = Router(tags=["identity"])
router.add_router("", authentication_router)
router.add_router("", impersonation_router)
