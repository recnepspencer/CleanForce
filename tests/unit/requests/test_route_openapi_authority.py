from __future__ import annotations

import json

import pytest
from backend_platform.api import create_api
from backend_platform.api.errors import PlatformDeclarationError
from django.core.management import call_command
from ninja import Router


def test_governed_api_generates_openapi_from_declared_routes(tmp_path) -> None:
    output = tmp_path / "openapi.json"

    call_command("generate_platform_openapi", output=str(output))

    document = json.loads(output.read_text(encoding="utf-8"))
    assert "get" in document["paths"]["/api/consumer/items/{item_id}"]


def test_governed_api_rejects_an_undeclared_executable_route() -> None:
    api = create_api(title="Route authority test", version="route-authority-test")
    router = Router()

    def raw_endpoint(request):
        del request
        return {"status": "raw"}

    router.add_api_operation("/raw", ["GET"], raw_endpoint)
    api.add_router("", router)

    with pytest.raises(PlatformDeclarationError) as captured:
        _ = api.urls

    assert captured.value.code == "route_graph_undeclared_operation"
    assert captured.value.detail == {"undeclared_route": {"method": "GET", "path": "/raw"}}
