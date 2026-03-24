"""
Load sample data for testing: both sections (Play to 8, and 9th to 12th), teachers, staff, students, challans.
Run: python manage.py load_test_data
"""
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from core.models import (
    Grade,
    Subject,
    Teacher,
    TeacherGradeSubject,
    Student,
    Staff,
    FeeChallan,
)


class Command(BaseCommand):
    help = "Load test data: grades (both sections), teachers, staff, students, fee challans."

    def handle(self, *args, **options):
        self.stdout.write("Loading test data...")

        # Section 1: Play to 8th — Play, Nursery, Prep, 1, 2, 3, 4, 5, 6, 7, 8
        play_to_8_grades = [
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
        # Section 2: 9th to 12th
        matric_inter_grades = [
            ("9th", 11),
            ("10th", 12),
            ("11th", 13),
            ("12th", 14),
        ]

        grades = {}
        for name, order in play_to_8_grades:
            grade, _ = Grade.objects.get_or_create(
                name=name,
                defaults={"order": order, "section": Grade.SECTION_PLAY_TO_8},
            )
            grades[name] = grade
            self.stdout.write(self.style.SUCCESS(f"  Grade (Play-8): {name}"))

        for name, order in matric_inter_grades:
            grade, _ = Grade.objects.get_or_create(
                name=name,
                defaults={"order": order, "section": Grade.SECTION_MATRIC_INTER},
            )
            grades[name] = grade
            self.stdout.write(self.style.SUCCESS(f"  Grade (9th–12th): {name}"))

        # Canonical subjects: Arts = Urdu, Islamiat, Pak Studies, Tarjama
        subject_names = [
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
        subjects = {}
        for name in subject_names:
            subj, _ = Subject.objects.get_or_create(name=name)
            subjects[name] = subj
        self.stdout.write(self.style.SUCCESS(f"  Subjects: {', '.join(subject_names)}"))

        # Play to 8 teachers (3 teachers – you set salary manually)
        play_to_8_data = [
            ("Ms. Fatima", "0300-1110001", "fatima@academy.test", ["Play", "Nursery", "Prep"]),
            ("Mr. Ahmed Khan", "0300-2220002", "ahmed@academy.test", ["1", "2", "3"]),
            ("Ms. Sara Ali", "0300-3330003", "sara@academy.test", ["4", "5", "6", "7", "8"]),
        ]
        for name, phone, email, grade_names in play_to_8_data:
            teacher, _ = Teacher.objects.get_or_create(
                name=name,
                defaults={
                    "phone": phone,
                    "email": email,
                    "teacher_type": Teacher.TEACHER_TYPE_PLAY_TO_8,
                },
            )
            if teacher.teacher_type != Teacher.TEACHER_TYPE_PLAY_TO_8:
                teacher.teacher_type = Teacher.TEACHER_TYPE_PLAY_TO_8
                teacher.save()
            for g in grade_names:
                teacher.grades.add(grades[g])
            self.stdout.write(self.style.SUCCESS(f"  Teacher (Play-8): {name}"))

        # Subject-wise teachers for 9th to 12th
        subject_wise_data = [
            ("Sir Imran", "Math", ["9th", "10th", "11th", "12th"], 15),
            ("Maam Sana", "Physics", ["9th", "10th", "11th", "12th"], 12),
            ("Sir Waqas", "English", ["9th", "10th"], 10),
        ]
        for teacher_name, subject_name, grade_names, pct in subject_wise_data:
            teacher, _ = Teacher.objects.get_or_create(
                name=teacher_name,
                defaults={"teacher_type": Teacher.TEACHER_TYPE_SUBJECT_WISE},
            )
            if teacher.teacher_type != Teacher.TEACHER_TYPE_SUBJECT_WISE:
                teacher.teacher_type = Teacher.TEACHER_TYPE_SUBJECT_WISE
                teacher.save()
            subj = subjects[subject_name]
            for gname in grade_names:
                g = grades[gname]
                TeacherGradeSubject.objects.get_or_create(
                    teacher=teacher,
                    grade=g,
                    subject=subj,
                    defaults={"percentage_of_fee": Decimal(str(pct))},
                )
            self.stdout.write(self.style.SUCCESS(f"  Teacher (subject-wise): {teacher_name} – {subject_name}"))

        # Staff (other)
        staff_data = [
            ("Rashid", "Peon"),
            ("Farida", "Clerk"),
        ]
        for name, role in staff_data:
            Staff.objects.get_or_create(name=name, defaults={"role": role})
        self.stdout.write(self.style.SUCCESS("  Staff: Rashid, Farida"))

        # Students: some in Play–8, some in 9th–12th (different fees)
        students_data = [
            ("T-P-01", "Ali", "Hassan", "Play", 2000),
            ("T-P-02", "Aisha", "Khan", "Play", 2000),
            ("T-1-01", "Hassan", "Ali", "1", 3000),
            ("T-2-01", "Yusuf", "Ahmed", "2", 3500),
            ("T-8-01", "Hana", "Mirza", "8", 4500),
            ("T-9-01", "Ibrahim", "Farooq", "9th", 5000),
            ("T-9-02", "Zainab", "Raza", "9th", 3500),
            ("T-10-01", "Omar", "Malik", "10th", 5500),
            ("T-11-01", "Mariam", "Siddiqui", "11th", 6000),
            ("T-12-01", "Layla", "Hussain", "12th", 6500),
        ]
        enrollments = {
            "T-9-01": ["Math", "Physics", "English", "Arts"],
            "T-9-02": ["Math", "Physics", "English", "Arts"],
            "T-10-01": ["Math", "Physics", "English", "Arts"],
            "T-11-01": ["Math", "Physics", "English", "Chemistry", "Computer", "Arts"],
            "T-12-01": ["Math", "Physics", "English", "Chemistry", "Bio", "Arts"],
        }
        for roll_no, first, last, grade_name, fee in students_data:
            student, _ = Student.objects.get_or_create(
                roll_no=roll_no,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "grade": grades[grade_name],
                    "fee_amount": Decimal(str(fee)),
                    "guardian_name": f"Guardian of {first}",
                    "phone": "0300-0000000",
                },
            )
            if roll_no in enrollments:
                student.subjects.set([subjects[n] for n in enrollments[roll_no]])
            self.stdout.write(self.style.SUCCESS(f"  Student: {first} {last} ({roll_no}) – Rs.{fee}"))

        # Fee challans
        today = date.today()
        for student in Student.objects.all():
            FeeChallan.objects.get_or_create(
                student=student,
                amount=student.fee_amount,
                due_date=today.replace(day=15),
                defaults={"paid": False},
            )
            last_month = (today.replace(day=1) - timedelta(days=1)).replace(day=15)
            FeeChallan.objects.get_or_create(
                student=student,
                amount=student.fee_amount,
                due_date=last_month,
                defaults={"paid": True},
            )
        self.stdout.write(self.style.SUCCESS("  Fee challans created (this month + last month)."))

        self.stdout.write(self.style.SUCCESS("\nTest data loaded."))
        self.stdout.write("  Admin: Add/edit Students, Teachers, Staff, Grades, Subjects.")
        self.stdout.write("  Salary report: Play-8 = enter amounts; 9th–12th = calculated from your %.")
