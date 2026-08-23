from __future__ import annotations

from django.db import migrations, models
import uuid


class Migration(migrations.Migration):
    initial = True

    dependencies = ()

    operations = [
        migrations.CreateModel(
            name="PlatformAuditEventRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
                    ),
                ),
                ("event_key", models.CharField(max_length=255)),
                ("occurred_at", models.DateTimeField()),
                ("actor_user_id", models.UUIDField(null=True, blank=True)),
                ("actor_email", models.EmailField(max_length=254, null=True, blank=True)),
                ("subject_domain", models.CharField(max_length=255)),
                ("subject_entity_type", models.CharField(max_length=255)),
                ("subject_entity_id", models.CharField(max_length=255)),
                ("outcome", models.CharField(max_length=32)),
                ("metadata", models.JSONField(default=dict)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"db_table": "platform_audit_events"},
        ),
        migrations.CreateModel(
            name="PlatformJobRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                ("payload", models.JSONField(default=dict)),
                ("idempotency_key", models.CharField(max_length=512, null=True, blank=True)),
                ("metadata", models.JSONField(default=dict)),
                (
                    "status",
                    models.CharField(
                        max_length=32,
                        default="pending",
                        choices=[
                            ("pending", "Pending"),
                            ("running", "Running"),
                            ("succeeded", "Succeeded"),
                            ("failed", "Failed"),
                        ],
                    ),
                ),
                ("attempts", models.PositiveIntegerField(default=0)),
                ("available_at", models.DateTimeField(auto_now_add=True)),
                ("started_at", models.DateTimeField(null=True, blank=True)),
                ("finished_at", models.DateTimeField(null=True, blank=True)),
                ("last_error", models.TextField(null=True, blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"db_table": "platform_jobs"},
        ),
        migrations.AddIndex(
            model_name="platformjobrecord",
            index=models.Index(
                fields=["status", "available_at"], name="plat_jobs_status_avail_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="platformjobrecord",
            index=models.Index(fields=["name"], name="plat_jobs_name_idx"),
        ),
        migrations.AddConstraint(
            model_name="platformjobrecord",
            constraint=models.UniqueConstraint(
                fields=("idempotency_key",),
                condition=models.Q(("idempotency_key__isnull", False)),
                name="platform_jobs_idempotency_key_unique",
            ),
        ),
        migrations.CreateModel(
            name="PlatformOperationMeasurementRecord",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
                    ),
                ),
                ("operation_key", models.CharField(max_length=255)),
                ("recorded_at", models.DateTimeField()),
                ("outcome", models.CharField(max_length=32)),
                ("failure_class", models.CharField(max_length=255, null=True, blank=True)),
                ("duration_ms", models.FloatField()),
                ("counters", models.JSONField(default=dict)),
                ("metadata", models.JSONField(default=dict)),
                ("persisted_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"db_table": "platform_operation_measurements"},
        ),
        migrations.AddIndex(
            model_name="platformoperationmeasurementrecord",
            index=models.Index(
                fields=["operation_key", "recorded_at"],
                name="plat_measurements_op_rec_idx",
            ),
        ),
    ]
