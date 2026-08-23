from backend_platform.api import create_api
from cleanforce_identity.api import router as identity_router
from consumer_domain import router as consumer_router
from django.contrib import admin
from django.urls import include, path

api = create_api(title="Example consumer", version="1.0")
api.add_router("", identity_router)
api.add_router("", consumer_router)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("backend_platform.urls")),
    path("api/", api.urls),
]
