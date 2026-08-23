from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("backend_platform", "0004_platform_attachment_artifacts"),
    ]

    operations = [
        migrations.CreateModel(
            name="PlatformConcurrencyRecord",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("authority_scope_id", models.CharField(max_length=255)),
                ("operation_id", models.CharField(max_length=255)),
                ("resource_key", models.TextField()),
                ("resource_key_digest", models.CharField(max_length=64)),
                ("current_revision", models.BigIntegerField()),
            ],
            options={"db_table": "backend_platform_concurrency"},
        ),
        migrations.AddConstraint(
            model_name="platformconcurrencyrecord",
            constraint=models.UniqueConstraint(
                fields=("authority_scope_id", "operation_id", "resource_key_digest"),
                name="platform_concurrency_scope_operation_resource_uq",
            ),
        ),
        migrations.CreateModel(
            name="PlatformIdempotencyRecord",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("operation_id", models.CharField(max_length=255)),
                ("request_key", models.TextField()),
                ("request_key_digest", models.CharField(max_length=64)),
                ("authority_scope_id", models.CharField(max_length=255)),
                ("subject_id", models.CharField(max_length=255)),
                ("authority_fingerprint", models.CharField(max_length=64)),
                ("request_fingerprint", models.CharField(max_length=64)),
                ("response", models.JSONField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "db_table": "backend_platform_idempotency",
            },
        ),
        migrations.AddConstraint(
            model_name="platformidempotencyrecord",
            constraint=models.UniqueConstraint(
                fields=(
                    "operation_id",
                    "authority_scope_id",
                    "subject_id",
                    "authority_fingerprint",
                    "request_key_digest",
                ),
                name="platform_idempotency_authority_request_uq",
            ),
        ),
    ]
