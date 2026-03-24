from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from .models import Grade, Subject, Teacher, TeacherGradeSubject, Student, FeeChallan
from .constants import TEACHER_FEE_SHARE, ACADEMY_FEE_SHARE


class HomeViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.url = reverse("core:home")

    def test_home_returns_200(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_home_context_has_dashboard_counts(self):
        response = self.client.get(self.url)
        self.assertIn("total_students", response.context)
        self.assertIn("total_teachers", response.context)
        self.assertIn("total_grades", response.context)
        self.assertIn("fee_due_this_month", response.context)
        self.assertIn("unpaid_count", response.context)


class SalaryCalculationTest(TestCase):
    def test_subject_wise_teacher_salary_from_percentage(self):
        grade = Grade.objects.create(name="9th", order=10, section=Grade.SECTION_MATRIC_INTER)
        subject = Subject.objects.create(name="Maths")
        teacher = Teacher.objects.create(name="Sir Imran", teacher_type=Teacher.TEACHER_TYPE_SUBJECT_WISE)
        TeacherGradeSubject.objects.create(teacher=teacher, grade=grade, subject=subject, percentage_of_fee=Decimal("15"))
        s1 = Student.objects.create(first_name="Ali", last_name="Khan", roll_no="9-001", grade=grade, fee_amount=Decimal("1000.00"))
        s2 = Student.objects.create(first_name="Sara", last_name="Ali", roll_no="9-002", grade=grade, fee_amount=Decimal("500.00"))
        s1.subjects.add(subject)
        s2.subjects.add(subject)
        # 15% of 1000 + 15% of 500 = 150 + 75 = 225
        self.assertEqual(teacher.calculated_salary_subject_wise(), Decimal("225.00"))

    def test_fee_challan_teacher_and_academy_share(self):
        grade = Grade.objects.create(name="Nursery", order=0, section=Grade.SECTION_PLAY_TO_8)
        student = Student.objects.create(
            first_name="Sara", last_name="Khan", roll_no="N-001", grade=grade, fee_amount=Decimal("500.00"),
        )
        challan = FeeChallan.objects.create(student=student, amount=Decimal("500.00"), due_date="2025-03-15")
        self.assertEqual(challan.teacher_share(), (Decimal("500") * TEACHER_FEE_SHARE).quantize(Decimal("0.01")))
        self.assertEqual(challan.academy_share(), (Decimal("500") * ACADEMY_FEE_SHARE).quantize(Decimal("0.01")))


class ChallanPdfViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        grade = Grade.objects.create(name="2", order=2, section=Grade.SECTION_PLAY_TO_8)
        self.student = Student.objects.create(
            first_name="Test", last_name="Student", roll_no="G2-001", grade=grade, fee_amount=Decimal("800.00"),
        )
        self.challan = FeeChallan.objects.create(
            student=self.student, amount=Decimal("800.00"), due_date="2025-04-01",
        )

    def test_challan_pdf_requires_login(self):
        response = self.client.get(reverse("core:challan_pdf", args=[self.challan.id]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))

    def test_challan_pdf_returns_pdf_when_authenticated(self):
        from django.contrib.auth import get_user_model
        get_user_model().objects.create_superuser("admin", "admin@test.com", "password")
        self.client.login(username="admin", password="password")
        response = self.client.get(reverse("core:challan_pdf", args=[self.challan.id]))
        try:
            import xhtml2pdf  # noqa: F401
        except ImportError:
            self.assertEqual(response.status_code, 503)
        else:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get("Content-Type", ""), "application/pdf")


class ChallanListViewTest(TestCase):
    def test_challan_list_requires_login(self):
        response = self.client.get(reverse("core:challan_list"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))


class SalaryReportViewTest(TestCase):
    def test_salary_report_requires_login(self):
        response = self.client.get(reverse("core:salary_report"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))
