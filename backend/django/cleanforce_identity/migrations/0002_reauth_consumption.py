from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("cleanforce_identity", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="ReauthChallengeConsumptionRecord",
            fields=[
                (
                    "challenge_id",
                    models.UUIDField(primary_key=True, serialize=False),
                ),
                ("actor_user_id", models.UUIDField()),
                ("session_key_digest", models.CharField(max_length=64)),
                ("meaning", models.CharField(max_length=255)),
                ("consumed_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"db_table": "identity_reauth_consumptions"},
        ),
    ]
