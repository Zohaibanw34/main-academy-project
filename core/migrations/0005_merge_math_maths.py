# Generated migration: merge duplicate Math/Maths subject into one

from django.db import migrations


def merge_maths_into_math(apps, schema_editor):
    Subject = apps.get_model("core", "Subject")
    TeacherGradeSubject = apps.get_model("core", "TeacherGradeSubject")
    StudentSubjectEnrollment = apps.get_model("core", "StudentSubjectEnrollment")

    math = Subject.objects.filter(name="Math").first()
    maths = Subject.objects.filter(name="Maths").first()

    if not maths:
        return  # No "Maths" to remove

    if math:
        # Reassign TeacherGradeSubject: Maths -> Math (avoid duplicate teacher+grade+subject)
        for tgs in TeacherGradeSubject.objects.filter(subject=maths):
            if not TeacherGradeSubject.objects.filter(
                teacher=tgs.teacher, grade=tgs.grade, subject=math
            ).exists():
                tgs.subject = math
                tgs.save()
            else:
                tgs.delete()
        TeacherGradeSubject.objects.filter(subject=maths).delete()

        # Reassign StudentSubjectEnrollment: Maths -> Math (avoid duplicate student+subject)
        for enr in StudentSubjectEnrollment.objects.filter(subject=maths):
            if not StudentSubjectEnrollment.objects.filter(
                student=enr.student, subject=math
            ).exists():
                enr.subject = math
                enr.save()
            else:
                enr.delete()
        StudentSubjectEnrollment.objects.filter(subject=maths).delete()

        maths.delete()
    else:
        # Only "Maths" exists: rename to "Math"
        maths.name = "Math"
        maths.save()


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0004_default_subjects"),
    ]

    operations = [
        migrations.RunPython(merge_maths_into_math, noop),
    ]
