from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("backend_platform", "0002_platform_job_runtime_hardening"),
    ]

    operations = [
        migrations.AddField(
            model_name="platformauditeventrecord",
            name="effective_email",
            field=models.EmailField(blank=True, max_length=254, null=True),
        ),
        migrations.AddField(
            model_name="platformauditeventrecord",
            name="effective_user_id",
            field=models.UUIDField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="platformauditeventrecord",
            name="is_impersonating",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="platformauditeventrecord",
            name="principal_id",
            field=models.UUIDField(blank=True, null=True),
        ),
    ]
