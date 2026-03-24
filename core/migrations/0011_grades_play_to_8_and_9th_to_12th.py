# Data migration: classes = Play, Nursery, Prep, 1-8 (Play to 8th) and 9th, 10th, 11th, 12th (9th to 12th)

from django.db import migrations

PLAY_TO_8_GRADES = [
    ("Play", 0),
    ("Nursery", 1),
    ("Prep", 2),
    ("1", 3),
    ("2", 4),
    ("3", 5),
    ("4", 6),
    ("5", 7),
    ("6", 8),
    ("7", 9),
    ("8", 10),
]

MATRIC_INTER_GRADES = [
    ("9th", 11),
    ("10th", 12),
    ("11th", 13),
    ("12th", 14),
]


def ensure_grades(apps, schema_editor):
    Grade = apps.get_model("core", "Grade")
    section_play_to_8 = "play_to_8"
    section_matric = "matric_inter"
    # Ensure all Play to 8th grades exist with correct order
    for name, order in PLAY_TO_8_GRADES:
        grade, created = Grade.objects.get_or_create(
            name=name,
            defaults={"order": order, "section": section_play_to_8},
        )
        if not created and grade.section == section_play_to_8:
            grade.order = order
            grade.save(update_fields=["order"])
    # Rename 1st Year -> 11th, 2nd Year -> 12th before creating 11th/12th so we don't duplicate
    for old_name, new_name in [("1st Year", "11th"), ("2nd Year", "12th")]:
        Grade.objects.filter(name=old_name, section=section_matric).update(name=new_name)
    # Ensure all 9th to 12th grades exist with correct order
    for name, order in MATRIC_INTER_GRADES:
        grade, created = Grade.objects.get_or_create(
            name=name,
            defaults={"order": order, "section": section_matric},
        )
        if not created and grade.section == section_matric:
            grade.order = order
            grade.save(update_fields=["order"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0010_ensure_canonical_subjects"),
    ]

    operations = [
        migrations.RunPython(ensure_grades, migrations.RunPython.noop),
    ]
