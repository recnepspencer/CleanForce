from __future__ import annotations

import backend_platform.resources as resources
from backend_platform.api import (
    ResourceResponseArtifact,
    render_resource_response,
    resource_response,
    transport,
)


def test_api_facade_owns_response_construction_and_rendering() -> None:
    artifact = resource_response(
        {"status": "ready"},
        resource_key="consumer.example",
    )

    assert isinstance(artifact, ResourceResponseArtifact)
    assert render_resource_response(artifact) == {"status": "ready"}
    assert not hasattr(resources, "ResourceResponseArtifact")
    assert not hasattr(resources, "resource_response")
    assert not hasattr(transport, "resource_response")
