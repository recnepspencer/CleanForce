from __future__ import annotations

from uuid import UUID

from backend_platform.contracts import ProjectionContract


class PlatformUserProjection(ProjectionContract):
    id: UUID
    email: str | None = None
    full_name: str | None = None
    is_active: bool = True
