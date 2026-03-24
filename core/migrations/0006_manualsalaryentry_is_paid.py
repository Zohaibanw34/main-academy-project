from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0005_merge_math_maths"),
    ]

    operations = [
        migrations.AddField(
            model_name="manualsalaryentry",
            name="is_paid",
            field=models.BooleanField(default=False, help_text="Whether this salary entry has been given/paid."),
        ),
    ]

