from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("news", "0004_airequestbudget")]

    operations = [
        migrations.AddField(
            model_name="dailybriefing",
            name="omitted_news",
            field=models.JSONField(
                blank=True, default=None, null=True,
                verbose_name="생성 당시 미반영 뉴스",
            ),
        ),
    ]
