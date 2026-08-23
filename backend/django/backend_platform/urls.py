from __future__ import annotations

from django.http import HttpRequest, JsonResponse
from django.urls import path

from backend_platform.api.constants import API_HEALTH_SERVICE


def healthcheck(request: HttpRequest) -> JsonResponse:
    return JsonResponse({"status": "ok", "service": API_HEALTH_SERVICE})


urlpatterns = [
    path("health/", healthcheck),
]
