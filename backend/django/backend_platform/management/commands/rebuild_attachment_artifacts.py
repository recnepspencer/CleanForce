from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError

from backend_platform.attachments import (
    AttachmentArtifactOwnerApp,
    AttachmentArtifactOwnerEntity,
    rebuild_attachment_artifacts_for_inventory,
)


class Command(BaseCommand):
    help = "Rebuild derived attachment artifacts for a registered owner inventory."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument(
            "--owner-app",
            required=True,
            choices=[member.value for member in AttachmentArtifactOwnerApp],
        )
        parser.add_argument(
            "--owner-entity",
            required=True,
            choices=[member.value for member in AttachmentArtifactOwnerEntity],
        )
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--force", action="store_true")

    def handle(self, *args: object, **options: object) -> None:
        raw_owner_app = options.get("owner_app")
        raw_owner_entity = options.get("owner_entity")
        raw_limit = options.get("limit")
        force = bool(options.get("force"))

        if not isinstance(raw_owner_app, str) or not isinstance(raw_owner_entity, str):
            raise CommandError("Both --owner-app and --owner-entity are required.")

        owner_app = AttachmentArtifactOwnerApp(raw_owner_app)
        owner_entity = AttachmentArtifactOwnerEntity(raw_owner_entity)
        limit = raw_limit if isinstance(raw_limit, int) else None

        result = rebuild_attachment_artifacts_for_inventory(
            owner_app=owner_app,
            owner_entity=owner_entity,
            force=force,
            limit=limit,
        )
        self.stdout.write(
            self.style.SUCCESS(
                "Processed "
                f"{result.owners_processed} owner(s), considered {result.artifacts_considered} artifact(s), "
                f"and dispatched {result.conversion_jobs_dispatched} conversion job(s)."
            )
        )
