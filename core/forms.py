from django import forms
from .models import Subject, Student, Teacher, Grade, Staff


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ("name",)


# Canonical subjects shown when adding a student (Arts = Urdu, Islamiat, Pak Studies, Tarjama)
STUDENT_SUBJECT_CHOICES = [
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


class StudentForm(forms.ModelForm):
    # Allow selecting the subjects a student will study (only canonical list)
    subjects = forms.ModelMultipleChoiceField(
        queryset=Subject.objects.filter(name__in=STUDENT_SUBJECT_CHOICES).order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Select the subjects this student will study (mainly for 9th to 12th).",
    )

    class Meta:
        model = Student
        fields = (
            "first_name",
            "last_name",
            "roll_no",
            "grade",
            "fee_amount",
            "guardian_name",
            "phone",
            "subjects",
        )


class TeacherForm(forms.ModelForm):
    # For 9th to 12th (subject-wise) teachers: which subjects they teach (in all 9th–12th grades)
    teacher_subjects = forms.ModelMultipleChoiceField(
        queryset=Subject.objects.filter(name__in=STUDENT_SUBJECT_CHOICES).order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
        label="Subjects taught (9th to 12th)",
        help_text="Only for subject-wise teachers. Select the subjects this teacher teaches.",
    )

    class Meta:
        model = Teacher
        fields = (
            "name",
            "phone",
            "email",
            "teacher_type",
            "grades",
        )
        widgets = {
            "grades": forms.CheckboxSelectMultiple(),
        }


class StaffForm(forms.ModelForm):
    class Meta:
        model = Staff
        fields = ("name", "role", "phone", "email")
