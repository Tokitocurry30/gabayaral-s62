from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_platformroleassignment_is_senior_and_more")]
    operations = [
        migrations.CreateModel(
            name="AuthAttemptWindow",
            fields=[
                ("key", models.CharField(max_length=64, primary_key=True, serialize=False)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("attempts", models.PositiveIntegerField()),
            ],
        ),
    ]
