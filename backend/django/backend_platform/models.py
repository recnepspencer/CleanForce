# pyright: reportUnknownVariableType=false

from __future__ import annotations

import uuid

from django.db import models


class PlatformAuditEventRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_key = models.CharField(max_length=255)
    occurred_at = models.DateTimeField()
    actor_user_id = models.UUIDField(null=True, blank=True)
    actor_email = models.EmailField(null=True, blank=True)
    principal_id = models.UUIDField(null=True, blank=True)
    effective_user_id = models.UUIDField(null=True, blank=True)
    effective_email = models.EmailField(null=True, blank=True)
    is_impersonating = models.BooleanField(default=False)
    subject_domain = models.CharField(max_length=255)
    subject_entity_type = models.CharField(max_length=255)
    subject_entity_id = models.CharField(max_length=255)
    outcome = models.CharField(max_length=32)
    metadata = models.JSONField(default=dict)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "platform_audit_events"


class PlatformJobRecord(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    payload = models.JSONField(default=dict)
    idempotency_key = models.CharField(max_length=512, null=True, blank=True)
    metadata = models.JSONField(default=dict)
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=3)
    available_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    lease_expires_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "platform_jobs"
        indexes = [
            models.Index(fields=["status", "available_at"], name="plat_jobs_status_avail_idx"),
            models.Index(fields=["status", "lease_expires_at"], name="plat_jobs_status_lease_idx"),
            models.Index(fields=["name"], name="plat_jobs_name_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="platform_jobs_idempotency_key_unique",
            )
        ]


class PlatformOperationMeasurementRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operation_key = models.CharField(max_length=255)
    recorded_at = models.DateTimeField()
    outcome = models.CharField(max_length=32)
    failure_class = models.CharField(max_length=255, null=True, blank=True)
    duration_ms = models.FloatField()
    counters = models.JSONField(default=dict)
    metadata = models.JSONField(default=dict)
    persisted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "platform_operation_measurements"
        indexes = [
            models.Index(
                fields=["operation_key", "recorded_at"], name="plat_measurements_op_rec_idx"
            )
        ]


class PlatformIdempotencyRecord(models.Model):
    operation_id = models.CharField(max_length=255)
    request_key = models.TextField()
    request_key_digest = models.CharField(max_length=64)
    authority_scope_id = models.CharField(max_length=255)
    subject_id = models.CharField(max_length=255)
    authority_fingerprint = models.CharField(max_length=64)
    request_fingerprint = models.CharField(max_length=64)
    response = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "backend_platform_idempotency"
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "operation_id",
                    "authority_scope_id",
                    "subject_id",
                    "authority_fingerprint",
                    "request_key_digest",
                ],
                name="platform_idempotency_authority_request_uq",
            )
        ]


class PlatformConcurrencyRecord(models.Model):
    authority_scope_id = models.CharField(max_length=255)
    operation_id = models.CharField(max_length=255)
    resource_key = models.TextField()
    resource_key_digest = models.CharField(max_length=64)
    current_revision = models.BigIntegerField()

    class Meta:
        db_table = "backend_platform_concurrency"
        constraints = [
            models.UniqueConstraint(
                fields=["authority_scope_id", "operation_id", "resource_key_digest"],
                name="platform_concurrency_scope_operation_resource_uq",
            )
        ]


class PlatformAttachmentArtifactRecord(models.Model):
    class Kind(models.TextChoices):
        PREVIEW_PDF = "preview_pdf", "Preview PDF"
        PREVIEW_JPEG = "preview_jpeg", "Preview JPEG"
        THUMBNAIL_JPEG = "thumbnail_jpeg", "Thumbnail JPEG"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"
        NOT_SUPPORTED = "not_supported", "Not Supported"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_app = models.CharField(max_length=64)
    owner_entity = models.CharField(max_length=64)
    owner_id = models.UUIDField()
    kind = models.CharField(max_length=32, choices=Kind.choices)
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.PENDING)
    mime_type = models.CharField(max_length=255, blank=True, null=True)
    file_size = models.BigIntegerField(blank=True, null=True)
    storage_bucket = models.CharField(max_length=255, blank=True, null=True)
    storage_key = models.CharField(max_length=1000, blank=True, null=True)
    checksum = models.CharField(max_length=128, blank=True, null=True)
    error_code = models.CharField(max_length=128, blank=True, null=True)
    error_detail = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "platform_attachment_artifacts"
        indexes = [
            models.Index(
                fields=["owner_app", "owner_entity", "owner_id"],
                name="plat_attach_art_owner_idx",
            ),
            models.Index(
                fields=["status", "kind"],
                name="plat_att_art_st_kind_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["owner_app", "owner_entity", "owner_id", "kind"],
                name="plat_att_art_owner_kind_uq",
            )
        ]
