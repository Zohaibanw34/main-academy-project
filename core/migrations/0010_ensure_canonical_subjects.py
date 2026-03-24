# Data migration: ensure canonical subjects exist (for Add Student form)

from django.db import migrations

CANONICAL_SUBJECTS = [
    "Arts",
    "Bio",
    "Chemistry",
    "Computer",
    "English",
    "Islamiat Ikhtyari",
    "Math",
    "Physical Education",
    "Physics",
]


def ensure_canonical_subjects(apps, schema_editor):
    Subject = apps.get_model("core", "Subject")
    for name in CANONICAL_SUBJECTS:
        Subject.objects.get_or_create(name=name)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0009_alter_manualsalaryentry_is_paid_exam_examresult"),
    ]

    operations = [
        migrations.RunPython(ensure_canonical_subjects, migrations.RunPython.noop),
    ]
