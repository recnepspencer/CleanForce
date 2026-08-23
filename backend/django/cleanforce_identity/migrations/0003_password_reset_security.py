import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("cleanforce_identity", "0002_reauth_consumption")]

    operations = [
        migrations.AddField(
            model_name="platformuser",
            name="password_reset_version",
            field=models.UUIDField(default=uuid.uuid4, editable=False),
        ),
        migrations.CreateModel(
            name="PasswordResetTokenRecord",
            fields=[
                (
                    "token_digest",
                    models.CharField(max_length=64, primary_key=True, serialize=False),
                ),
                ("user_id", models.UUIDField()),
                ("credential_version", models.UUIDField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"db_table": "identity_password_reset_tokens"},
        ),
    ]
