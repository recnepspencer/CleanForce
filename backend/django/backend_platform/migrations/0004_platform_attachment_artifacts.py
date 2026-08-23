from django.db import migrations, models
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("backend_platform", "0003_platform_audit_impersonation_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="PlatformAttachmentArtifactRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
                    ),
                ),
                ("owner_app", models.CharField(max_length=64)),
                ("owner_entity", models.CharField(max_length=64)),
                ("owner_id", models.UUIDField()),
                (
                    "kind",
                    models.CharField(
                        max_length=32,
                        choices=[
                            ("preview_pdf", "Preview PDF"),
                            ("preview_jpeg", "Preview JPEG"),
                            ("thumbnail_jpeg", "Thumbnail JPEG"),
                        ],
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        max_length=32,
                        default="pending",
                        choices=[
                            ("pending", "Pending"),
                            ("ready", "Ready"),
                            ("failed", "Failed"),
                            ("not_supported", "Not Supported"),
                        ],
                    ),
                ),
                ("mime_type", models.CharField(blank=True, max_length=255, null=True)),
                ("file_size", models.BigIntegerField(blank=True, null=True)),
                ("storage_bucket", models.CharField(blank=True, max_length=255, null=True)),
                ("storage_key", models.CharField(blank=True, max_length=1000, null=True)),
                ("checksum", models.CharField(blank=True, max_length=128, null=True)),
                ("error_code", models.CharField(blank=True, max_length=128, null=True)),
                ("error_detail", models.TextField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "db_table": "platform_attachment_artifacts",
            },
        ),
        migrations.AddIndex(
            model_name="platformattachmentartifactrecord",
            index=models.Index(
                fields=["owner_app", "owner_entity", "owner_id"],
                name="plat_attach_art_owner_idx",
            ),
        ),
        migrations.AddIndex(
            model_name="platformattachmentartifactrecord",
            index=models.Index(
                fields=["status", "kind"],
                name="plat_att_art_st_kind_idx",
            ),
        ),
        migrations.AddConstraint(
            model_name="platformattachmentartifactrecord",
            constraint=models.UniqueConstraint(
                fields=["owner_app", "owner_entity", "owner_id", "kind"],
                name="plat_att_art_owner_kind_uq",
            ),
        ),
    ]
