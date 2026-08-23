from django.apps import AppConfig


class BackendPlatformConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "backend_platform"
    verbose_name = "Backend Platform"
    platform_provider = "backend_platform.bootstrap.provider.BackendPlatformInfrastructureProvider"

    def ready(self) -> None:
        from backend_platform import checks as _checks  # noqa: F401
        from backend_platform.bootstrap import start_platform_providers

        start_platform_providers()
