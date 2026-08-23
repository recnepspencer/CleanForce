from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("backend_platform", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="platformjobrecord",
            name="lease_expires_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="platformjobrecord",
            name="max_attempts",
            field=models.PositiveIntegerField(default=3),
        ),
        migrations.AddIndex(
            model_name="platformjobrecord",
            index=models.Index(
                fields=["status", "lease_expires_at"], name="plat_jobs_status_lease_idx"
            ),
        ),
    ]
