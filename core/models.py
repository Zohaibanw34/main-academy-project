from django.db import models
from decimal import Decimal

from .constants import (
    TEACHER_FEE_SHARE,
    ACADEMY_FEE_SHARE,
    ARTS_SUBJECT_NAME,
    ARTS_SUBJECT_FEE,
)


# Section choices: Play to 8th (Play, Nursery, Prep, 1–8) vs 9th to 12th
class Grade(models.Model):
    SECTION_PLAY_TO_8 = "play_to_8"
    SECTION_MATRIC_INTER = "matric_inter"
    SECTION_CHOICES = [
        (SECTION_PLAY_TO_8, "Play to 8th"),
        (SECTION_MATRIC_INTER, "9th to 12th"),
    ]

    name = models.CharField(max_length=50)
    order = models.PositiveIntegerField(default=0)
    section = models.CharField(
        max_length=20,
        choices=SECTION_CHOICES,
        default=SECTION_PLAY_TO_8,
        help_text="Play to 8th = Play, Nursery, Prep, 1–8; 9th to 12th = subject-wise section",
    )

    class Meta:
        ordering = ("order", "name")

    def __str__(self):
        return self.name

    @property
    def is_play_to_8(self):
        return self.section == self.SECTION_PLAY_TO_8

    @property
    def is_matric_inter(self):
        return self.section == self.SECTION_MATRIC_INTER


class Subject(models.Model):
    """Subject for 9th to 12th (e.g. Maths, Physics, English, Arts)."""
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class Teacher(models.Model):
    TEACHER_TYPE_PLAY_TO_8 = "play_to_8"
    TEACHER_TYPE_SUBJECT_WISE = "subject_wise"
    TEACHER_TYPE_CHOICES = [
        (TEACHER_TYPE_PLAY_TO_8, "Play to 8th (salary decided manually)"),
        (TEACHER_TYPE_SUBJECT_WISE, "9th to 12th (subject-wise, % of fee)"),
    ]

    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    teacher_type = models.CharField(
        max_length=20,
        choices=TEACHER_TYPE_CHOICES,
        default=TEACHER_TYPE_PLAY_TO_8,
    )
    # For Play to 8th: which grades this teacher handles
    grades = models.ManyToManyField(Grade, blank=True, related_name="teachers_play_to_8")

    def __str__(self):
        return self.name

    def is_play_to_8(self):
        return self.teacher_type == self.TEACHER_TYPE_PLAY_TO_8

    def is_subject_wise(self):
        return self.teacher_type == self.TEACHER_TYPE_SUBJECT_WISE

    def calculated_salary_subject_wise(self):
        """
        For subject-wise teachers: sum over each (grade, subject, percentage)
        using the fee split rule:

        - For students who study Arts: a fixed ARTS_SUBJECT_FEE amount of their
          monthly fee is allocated to the Arts subject.
        - The remaining fee (total - ARTS_SUBJECT_FEE) is divided equally among
          all other (non-Arts) subjects they study.
        - For students without Arts, their full fee is divided equally among
          all their subjects.

        - Arts: the teacher gets the full Rs. 500 per student (no percentage).
        - Other subjects: (per-subject fee share) × (percentage / 100).
        """
        if not self.is_subject_wise():
            return Decimal("0.00")
        total = Decimal("0.00")
        for tgs in self.teachergradesubject_set.select_related("grade", "subject").all():
            is_arts_subject = (tgs.subject.name or "").strip().lower() == ARTS_SUBJECT_NAME.lower()
            qs = Student.objects.filter(grade=tgs.grade, subjects=tgs.subject).prefetch_related("subjects")
            for student in qs:
                total_fee = student.fee_amount
                subjects_for_student = list(student.subjects.all())
                has_arts = any((s.name or "").strip().lower() == ARTS_SUBJECT_NAME.lower() for s in subjects_for_student)

                arts_share = Decimal("0.00")
                if has_arts:
                    arts_share = min(ARTS_SUBJECT_FEE, total_fee)

                non_arts_subjects = [
                    s for s in subjects_for_student
                    if (s.name or "").strip().lower() != ARTS_SUBJECT_NAME.lower()
                ]
                non_arts_count = len(non_arts_subjects) or 1

                if is_arts_subject:
                    per_subject_fee = arts_share
                    # Arts teacher gets the full Rs. 500 per student (no percentage)
                    total += per_subject_fee
                else:
                    remaining = total_fee - arts_share
                    per_subject_fee = remaining / Decimal(non_arts_count)
                    total += per_subject_fee * (tgs.percentage_of_fee / Decimal("100"))
        return total.quantize(Decimal("0.01"))


class TeacherGradeSubject(models.Model):
    """Subject-wise teacher: teaches a subject in a grade and gets X% of that grade's student fees."""
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, limit_choices_to={"teacher_type": Teacher.TEACHER_TYPE_SUBJECT_WISE})
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, limit_choices_to={"section": Grade.SECTION_MATRIC_INTER})
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    percentage_of_fee = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        help_text="Percentage of each student's fee (in this grade) that goes to this teacher for this subject.",
    )

    class Meta:
        unique_together = [["teacher", "grade", "subject"]]
        verbose_name = "Teacher grade subject"
        verbose_name_plural = "Teacher grade subjects"

    def __str__(self):
        return f"{self.teacher.name} – {self.grade.name} – {self.subject.name} ({self.percentage_of_fee}%)"


class Student(models.Model):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100, blank=True)
    roll_no = models.CharField(max_length=30, unique=True)
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT)

    # Fee is entered when adding student (can vary per student, e.g. for poor students)
    fee_amount = models.DecimalField(max_digits=10, decimal_places=2)

    guardian_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    admission_date = models.DateField(auto_now_add=True)
    # For 9th to 12th: which subjects the student studies (optional for Play–8)
    subjects = models.ManyToManyField(Subject, through="StudentSubjectEnrollment", blank=True, related_name="students")

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.roll_no})"


class StudentSubjectEnrollment(models.Model):
    """Which student studies which subject (used for subject-wise salary calculations)."""
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [[ "student", "subject" ]]
        verbose_name = "Student subject enrollment"
        verbose_name_plural = "Student subject enrollments"

    def __str__(self):
        return f"{self.student.roll_no} – {self.subject.name}"


class Staff(models.Model):
    """Other staff (non-teaching): salary entered manually like Play-to-8 teachers."""
    name = models.CharField(max_length=150)
    role = models.CharField(max_length=100, blank=True, help_text="e.g. Peon, Clerk, Guard")
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)

    def __str__(self):
        return f"{self.name}" + (f" ({self.role})" if self.role else "")


class ManualSalaryEntry(models.Model):
    """Manual salary: for Play-to-8 teachers and Staff. You decide the amount when generating salary."""
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        limit_choices_to={"teacher_type": Teacher.TEACHER_TYPE_PLAY_TO_8},
        related_name="manual_salary_entries",
    )
    staff = models.ForeignKey(
        Staff,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="manual_salary_entries",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    advance_deduction = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0"),
        help_text="Amount taken by teacher during the month (to be deducted from salary).",
    )
    period_month = models.PositiveSmallIntegerField(help_text="Month (1-12)")
    period_year = models.PositiveIntegerField(help_text="Year (e.g. 2025)")
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_paid = models.BooleanField(default=False, help_text="Whether this salary has been given to the teacher/staff for this period.")

    class Meta:
        verbose_name_plural = "Manual salary entries"
        ordering = ("-period_year", "-period_month", "teacher", "staff")

    def __str__(self):
        who = self.teacher.name if self.teacher_id else (self.staff.name if self.staff_id else "?")
        return f"{who} – {self.period_year}-{self.period_month:02d} – Rs.{self.amount}"

    def save(self, *args, **kwargs):
        if (self.teacher_id and self.staff_id) or (not self.teacher_id and not self.staff_id):
            raise ValueError("Set either teacher or staff, not both and not neither.")
        super().save(*args, **kwargs)


class AcademyMonthlyExpense(models.Model):
    """Spendings from academy share for a given month: principal, bills, ink, pages, other."""
    period_month = models.PositiveSmallIntegerField(help_text="Month (1-12)")
    period_year = models.PositiveIntegerField(help_text="Year (e.g. 2025)")
    principal_charges = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    bills = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    ink_charges = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    pages_charges = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    other_charges = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-period_year", "-period_month")
        unique_together = [["period_month", "period_year"]]

    def __str__(self):
        return f"Academy spendings – {self.period_year}-{self.period_month:02d}"

    def total_spendings(self):
        return (
            self.principal_charges + self.bills + self.ink_charges
            + self.pages_charges + self.other_charges
        ).quantize(Decimal("0.01"))


class FeeChallan(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="challans")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    paid = models.BooleanField(default=False)

    def teacher_share(self):
        return (self.amount * TEACHER_FEE_SHARE).quantize(Decimal("0.01"))

    def academy_share(self):
        return (self.amount * ACADEMY_FEE_SHARE).quantize(Decimal("0.01"))

    def __str__(self):
        return f"Challan {self.id} - {self.student}"


class Exam(models.Model):
    """Exam for a grade (e.g. Monthly Test March 2026)."""
    MONTHLY = "monthly"
    MIDTERM = "midterm"
    FINAL = "final"
    EXAM_TYPE_CHOICES = [
        (MONTHLY, "Monthly Test"),
        (MIDTERM, "Midterm"),
        (FINAL, "Final"),
    ]
    name = models.CharField(max_length=100, help_text="Display name, e.g. Monthly Test March 2026.")
    exam_type = models.CharField(max_length=20, choices=EXAM_TYPE_CHOICES, default=MONTHLY)
    year = models.PositiveIntegerField(help_text="Academic year, e.g. 2026")
    month = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Month (1–12) for monthly tests; optional for Midterm/Final.")
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, related_name="exams")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-year", "-month", "grade__order")
        unique_together = [["exam_type", "grade", "year", "month"]]

    def __str__(self):
        return self.name


class ExamResult(models.Model):
    """Marks for a student in an exam (optionally per subject)."""
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="results")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="exam_results")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, null=True, blank=True, help_text="Optional – can be null for overall Play–8th marks.")
    marks_obtained = models.DecimalField(max_digits=5, decimal_places=2)
    total_marks = models.DecimalField(max_digits=5, decimal_places=2)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ("student__roll_no", "subject__name")
        unique_together = [["exam", "student", "subject"]]

    def __str__(self):
        return f"{self.exam.name} – {self.student} – {self.subject or 'Overall'}"
