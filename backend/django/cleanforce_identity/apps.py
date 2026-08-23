from django.apps import AppConfig


class CleanForceIdentityConfig(AppConfig):
    default_auto_field: str = "django.db.models.BigAutoField"
    name = "cleanforce_identity"
    verbose_name = "Identity"

    def ready(self) -> None:
        from backend_platform.authorization import IdentityAuthority, configure_identity_authority

        from cleanforce_identity import checks as _checks  # noqa: F401
        from cleanforce_identity.facade import (
            apply_api_key_identity,
            current_identity,
            identity_is_present,
        )
        from cleanforce_identity.impersonation.facade import (
            read_active_impersonation_session,
        )

        configure_identity_authority(
            IdentityAuthority(
                resolve_identity=current_identity,
                read_impersonation_session=read_active_impersonation_session,
                identity_is_present=identity_is_present,
                write_api_key_identity=apply_api_key_identity,
            )
        )
