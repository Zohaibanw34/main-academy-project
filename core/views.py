import logging
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.http import HttpResponse
from django.template.loader import get_template
from django.views.decorators.http import require_http_methods

from .models import (
    AcademyMonthlyExpense,
    FeeChallan,
    Grade,
    ManualSalaryEntry,
    Staff,
    Student,
    Subject,
    Teacher,
)
from .constants import (
    ACADEMY_FEE_SHARE,
    TEACHER_FEE_SHARE,
    ARTS_SUBJECT_NAME,
    ARTS_SUBJECT_FEE,
)
from .forms import SubjectForm, StudentForm, StaffForm, TeacherForm
from .models import TeacherGradeSubject

logger = logging.getLogger(__name__)


def admin_login(request):
    """Custom admin login page for Mirror Science Academy."""
    if request.user.is_authenticated:
        return redirect(reverse("core:home"))
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        auth_login(request, form.get_user())
        next_url = request.GET.get("next") or request.POST.get("next") or reverse("core:home")
        return redirect(next_url)
    return render(
        request,
        "core/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


def home(request):
    from django.db.models import Sum

    today = date.today()
    play_to_8_grade_ids = list(
        Grade.objects.filter(section=Grade.SECTION_PLAY_TO_8).values_list("id", flat=True)
    )
    grade_9_to_12_ids = list(
        Grade.objects.filter(section=Grade.SECTION_MATRIC_INTER).values_list("id", flat=True)
    )

    # --- Play to 8th ---
    play_to_8_students = Student.objects.filter(grade_id__in=play_to_8_grade_ids)
    play_to_8_student_count = play_to_8_students.count()
    play_to_8_teacher_count = Teacher.objects.filter(
        teacher_type=Teacher.TEACHER_TYPE_PLAY_TO_8,
    ).count()
    play_to_8_grade_count = len(play_to_8_grade_ids)

    play_to_8_unpaid_challans = FeeChallan.objects.filter(
        paid=False,
        student__grade_id__in=play_to_8_grade_ids,
    )
    play_to_8_unpaid_count = play_to_8_unpaid_challans.count()
    play_to_8_unpaid_sum = (
        play_to_8_unpaid_challans.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    )
    play_to_8_challans_this_month = FeeChallan.objects.filter(
        due_date__year=today.year,
        due_date__month=today.month,
        student__grade_id__in=play_to_8_grade_ids,
    )
    play_to_8_unpaid_this_month_sum = (
        play_to_8_challans_this_month.filter(paid=False).aggregate(s=Sum("amount"))["s"]
        or Decimal("0")
    )
    students_p8_with_challan = play_to_8_challans_this_month.values_list(
        "student_id", flat=True
    ).distinct()
    play_to_8_expected_no_challan = (
        play_to_8_students.exclude(id__in=students_p8_with_challan).aggregate(
            s=Sum("fee_amount")
        )["s"]
        or Decimal("0")
    )
    play_to_8_fee_due_this_month = play_to_8_unpaid_this_month_sum + play_to_8_expected_no_challan

    # --- 9th to 12th ---
    students_9_to_12 = Student.objects.filter(grade_id__in=grade_9_to_12_ids)
    student_count_9_to_12 = students_9_to_12.count()
    teacher_count_9_to_12 = Teacher.objects.filter(
        teacher_type=Teacher.TEACHER_TYPE_SUBJECT_WISE,
    ).count()
    grade_count_9_to_12 = len(grade_9_to_12_ids)

    unpaid_challans_9_to_12 = FeeChallan.objects.filter(
        paid=False,
        student__grade_id__in=grade_9_to_12_ids,
    )
    unpaid_count_9_to_12 = unpaid_challans_9_to_12.count()
    unpaid_sum_9_to_12 = (
        unpaid_challans_9_to_12.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    )
    challans_9_to_12_this_month = FeeChallan.objects.filter(
        due_date__year=today.year,
        due_date__month=today.month,
        student__grade_id__in=grade_9_to_12_ids,
    )
    unpaid_this_month_9_to_12 = (
        challans_9_to_12_this_month.filter(paid=False).aggregate(s=Sum("amount"))["s"]
        or Decimal("0")
    )
    students_912_with_challan = challans_9_to_12_this_month.values_list(
        "student_id", flat=True
    ).distinct()
    expected_no_challan_9_to_12 = (
        students_9_to_12.exclude(id__in=students_912_with_challan).aggregate(
            s=Sum("fee_amount")
        )["s"]
        or Decimal("0")
    )
    fee_due_this_month_9_to_12 = unpaid_this_month_9_to_12 + expected_no_challan_9_to_12

    return render(
        request,
        "home.html",
        {
            "today": today,
            "play_to_8": {
                "student_count": play_to_8_student_count,
                "teacher_count": play_to_8_teacher_count,
                "grade_count": play_to_8_grade_count,
                "unpaid_count": play_to_8_unpaid_count,
                "unpaid_sum": play_to_8_unpaid_sum,
                "fee_due_this_month": play_to_8_fee_due_this_month,
            },
            "section_9_to_12": {
                "student_count": student_count_9_to_12,
                "teacher_count": teacher_count_9_to_12,
                "grade_count": grade_count_9_to_12,
                "unpaid_count": unpaid_count_9_to_12,
                "unpaid_sum": unpaid_sum_9_to_12,
                "fee_due_this_month": fee_due_this_month_9_to_12,
            },
        },
    )


def teacher_list(request):
    """List all teachers with their grades/subjects (public or login – adjust decorator if needed)."""
    teachers = Teacher.objects.prefetch_related(
        "grades",
        "teachergradesubject_set__grade",
        "teachergradesubject_set__subject",
    ).order_by("teacher_type", "name")
    return render(request, "core/teacher_list.html", {"teachers": teachers})


def student_list(request):
    """List all students with grade and optional filter by grade."""
    qs = Student.objects.select_related("grade").prefetch_related("subjects").order_by("grade__order", "roll_no")
    selected_grade_id = None
    grade_id = request.GET.get("grade")
    if grade_id:
        try:
            selected_grade_id = int(grade_id)
            qs = qs.filter(grade_id=selected_grade_id)
        except ValueError:
            pass
    grades_play_to_8 = Grade.objects.filter(section=Grade.SECTION_PLAY_TO_8).order_by("order", "name")
    grades_9th_to_12th = Grade.objects.filter(section=Grade.SECTION_MATRIC_INTER).order_by("order", "name")
    # Precompute next grade per student (for Promote button)
    students_with_actions = []
    for s in qs:
        next_grade = Grade.objects.filter(order__gt=s.grade.order).order_by("order").first()
        students_with_actions.append({"student": s, "next_grade": next_grade})
    return render(request, "core/student_list.html", {
        "students_with_actions": students_with_actions,
        "grades_play_to_8": grades_play_to_8,
        "grades_9th_to_12th": grades_9th_to_12th,
        "grades": list(grades_play_to_8) + list(grades_9th_to_12th),  # for filter dropdown
        "selected_grade_id": selected_grade_id,
    })


@login_required
@require_http_methods(["POST"])
def student_delete(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    name = str(student)
    student.delete()
    messages.success(request, f"Student “{name}” has been deleted.")
    return redirect("core:student_list")


@login_required
@require_http_methods(["POST"])
def student_promote(request, student_id):
    """Move student to the next class (by grade order)."""
    student = get_object_or_404(Student.objects.select_related("grade"), id=student_id)
    next_grade = Grade.objects.filter(order__gt=student.grade.order).order_by("order").first()
    if not next_grade:
        messages.warning(request, f"“{student}” is already in the highest grade. No promotion.")
        return redirect("core:student_list")
    old_grade = student.grade.name
    student.grade = next_grade
    student.save()
    messages.success(request, f"“{student}” promoted from {old_grade} to {next_grade.name}.")
    return redirect("core:student_list")


@login_required
@require_http_methods(["POST"])
def teacher_delete(request, teacher_id):
    teacher = get_object_or_404(Teacher, id=teacher_id)
    name = teacher.name
    teacher.delete()
    messages.success(request, f"Teacher “{name}” has been deleted.")
    return redirect("core:teacher_list")


def _challan_month_year_from_request(request):
    """Get (month, year) from GET or POST; default to current month/year."""
    today = date.today()
    month, year = today.month, today.year
    for key, getter in [("m", request.GET.get), ("month", request.POST.get)]:
        if getter(key):
            try:
                month = int(getter(key))
                if 1 <= month <= 12:
                    break
            except ValueError:
                pass
    for key, getter in [("y", request.GET.get), ("year", request.POST.get)]:
        if getter(key):
            try:
                year = int(getter(key))
                if year >= 2020 and year <= 2030:
                    break
            except ValueError:
                pass
    return month, year


@login_required
def challan_list(request):
    qs = FeeChallan.objects.select_related("student", "student__grade").order_by("-due_date", "-id")
    filter_unpaid = request.GET.get("unpaid") == "1"
    filter_month = request.GET.get("month") == "1"
    today = date.today()
    sel_month = request.GET.get("m")
    sel_year = request.GET.get("y")
    if sel_month and sel_year:
        try:
            m, y = int(sel_month), int(sel_year)
            if 1 <= m <= 12 and 2020 <= y <= 2030:
                qs = qs.filter(due_date__year=y, due_date__month=m)
        except ValueError:
            pass

    if filter_unpaid:
        qs = qs.filter(paid=False)
    if filter_month and not (sel_month and sel_year):
        qs = qs.filter(due_date__year=today.year, due_date__month=today.month)

    # POST actions on the current filtered set
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "generate_challans":
            month, year = _challan_month_year_from_request(request)
            due = date(year, month, 15)
            created = 0
            for student in Student.objects.select_related("grade").all():
                if not FeeChallan.objects.filter(
                    student=student, due_date__year=year, due_date__month=month
                ).exists():
                    FeeChallan.objects.create(
                        student=student,
                        amount=student.fee_amount,
                        due_date=due,
                        paid=False,
                    )
                    created += 1
            if created:
                messages.success(
                    request,
                    f"Generated {created} fee challan(s) for {due.strftime('%B %Y')}. Students who already had a challan for that month were skipped.",
                )
            else:
                messages.info(
                    request,
                    f"All students already have a challan for {due.strftime('%B %Y')}. No new challans created.",
                )
            return redirect(reverse("core:challan_list") + f"?m={month}&y={year}")
        elif action == "mark_all_paid":
            updated = qs.filter(paid=False).update(paid=True)
            if updated:
                messages.success(request, f"Marked {updated} challan(s) as paid for the current view.")
            else:
                messages.info(request, "No unpaid challans to mark as paid in the current view.")
            return redirect(request.get_full_path())
        elif action == "mark_all_unpaid":
            updated = qs.filter(paid=True).update(paid=False)
            if updated:
                messages.success(request, f"Marked {updated} challan(s) as unpaid for the current view.")
            else:
                messages.info(request, "No paid challans to mark as unpaid in the current view.")
            return redirect(request.get_full_path())
        elif action == "delete_selected":
            from urllib.parse import urlencode
            raw_ids = request.POST.getlist("challan_ids")
            ids = []
            for x in raw_ids:
                try:
                    ids.append(int(x))
                except (ValueError, TypeError):
                    pass
            to_delete = qs.filter(id__in=ids)
            count = to_delete.count()
            if count:
                to_delete.delete()
                messages.success(request, f"Deleted {count} selected challan(s).")
            else:
                messages.info(request, "No challans selected or selection invalid.")
            params = {}
            if request.GET.get("m"):
                params["m"] = request.GET.get("m")
            if request.GET.get("y"):
                params["y"] = request.GET.get("y")
            if request.GET.get("unpaid") == "1":
                params["unpaid"] = "1"
            if request.GET.get("month") == "1":
                params["month"] = "1"
            qs_str = "?" + urlencode(params) if params else ""
            return redirect(reverse("core:challan_list") + qs_str)
        elif action == "delete_all":
            count = qs.count()
            if count:
                qs.delete()
                messages.success(request, f"Deleted all {count} challan(s) in the current view.")
            else:
                messages.info(request, "There are no challans to delete in the current view.")
            from urllib.parse import urlencode
            params = {}
            if request.GET.get("m"):
                params["m"] = request.GET.get("m")
            if request.GET.get("y"):
                params["y"] = request.GET.get("y")
            if request.GET.get("unpaid") == "1":
                params["unpaid"] = "1"
            if request.GET.get("month") == "1":
                params["month"] = "1"
            qs_str = "?" + urlencode(params) if params else ""
            return redirect(reverse("core:challan_list") + qs_str)

    month_choices = [(i, date(2025, i, 1).strftime("%B")) for i in range(1, 13)]
    year_choices = list(range(today.year - 1, today.year + 2))
    try:
        sel_m = int(sel_month) if sel_month and 1 <= int(sel_month) <= 12 else None
    except (ValueError, TypeError):
        sel_m = None
    try:
        sel_y = int(sel_year) if sel_year and 2020 <= int(sel_year) <= 2030 else None
    except (ValueError, TypeError):
        sel_y = None
    total_challans_in_db = FeeChallan.objects.count()
    student_count = Student.objects.count()
    paid_count = qs.filter(paid=True).count()
    unpaid_count = qs.filter(paid=False).count()
    # When no challans exist at all, show students so user knows who to generate for
    students_for_challan = []
    if total_challans_in_db == 0 and student_count > 0:
        students_for_challan = list(
            Student.objects.select_related("grade").order_by("grade__order", "roll_no")[:50]
        )

    return render(
        request,
        "core/challan_list.html",
        {
            "challans": qs,
            "challan_paid_count": paid_count,
            "challan_unpaid_count": unpaid_count,
            "filter_unpaid": filter_unpaid,
            "filter_month": filter_month,
            "month_choices": month_choices,
            "year_choices": year_choices,
            "today": today,
            "sel_month": sel_month,
            "sel_year": sel_year,
            "sel_m": sel_m,
            "sel_y": sel_y,
            "total_challans_in_db": total_challans_in_db,
            "student_count": student_count,
            "students_for_challan": students_for_challan,
        },
    )


@login_required
@require_http_methods(["POST"])
def challan_mark_paid(request, challan_id):
    challan = get_object_or_404(FeeChallan, id=challan_id)
    challan.paid = True
    challan.save()
    messages.success(request, f"Fee marked as paid for challan #{challan.id} – {challan.student}.")
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url:
        return redirect(next_url)
    return redirect(reverse("core:challan_list"))


@login_required
@require_http_methods(["POST"])
def challan_mark_unpaid(request, challan_id):
    """Mark a challan back as unpaid (e.g. payment reversed)."""
    challan = get_object_or_404(FeeChallan, id=challan_id)
    challan.paid = False
    challan.save()
    messages.info(request, f"Fee marked as unpaid for challan #{challan.id} – {challan.student}.")
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url:
        return redirect(next_url)
    return redirect(reverse("core:challan_list"))


@login_required
@require_http_methods(["POST"])
def challan_delete(request, challan_id):
    """Delete a single challan."""
    challan = get_object_or_404(FeeChallan, id=challan_id)
    challan.delete()
    messages.success(request, f"Challan #{challan_id} deleted.")
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url:
        return redirect(next_url)
    return redirect(reverse("core:challan_list"))


@login_required
@require_http_methods(["GET", "POST"])
def add_subject(request):
    form = SubjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        subject = form.save()
        messages.success(request, f"Subject added: {subject.name}")
        return redirect("core:add_subject")
    return render(request, "core/add_subject.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def add_student(request):
    form = StudentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        student = form.save()
        messages.success(request, f"Student added: {student}")
        return redirect("core:add_student")
    return render(request, "core/add_student.html", {"form": form, "is_edit": False})


@login_required
@require_http_methods(["GET", "POST"])
def edit_student(request, student_id):
    student = get_object_or_404(Student, id=student_id)
    form = StudentForm(request.POST or None, instance=student)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Student “{student}” updated.")
        return redirect("core:student_detail", student_id=student.id)
    return render(request, "core/add_student.html", {"form": form, "student": student, "is_edit": True})


def _sync_teacher_subjects(teacher, subject_list):
    """For a subject-wise teacher, set TeacherGradeSubject to (grade 9th–12th) × subject_list. Default percentage 0."""
    if teacher.teacher_type != Teacher.TEACHER_TYPE_SUBJECT_WISE:
        return
    grades_9_12 = list(Grade.objects.filter(section=Grade.SECTION_MATRIC_INTER).order_by("order"))
    new_pairs = set((g.id, s.id) for g in grades_9_12 for s in subject_list)
    for g_id, s_id in new_pairs:
        TeacherGradeSubject.objects.get_or_create(
            teacher=teacher, grade_id=g_id, subject_id=s_id,
            defaults={"percentage_of_fee": Decimal("0")},
        )
    for tgs in TeacherGradeSubject.objects.filter(teacher=teacher).select_related("grade", "subject"):
        if (tgs.grade_id, tgs.subject_id) not in new_pairs:
            tgs.delete()


@login_required
@require_http_methods(["GET", "POST"])
def add_teacher(request):
    form = TeacherForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        teacher = form.save()
        subjects = form.cleaned_data.get("teacher_subjects") or []
        _sync_teacher_subjects(teacher, list(subjects))
        messages.success(request, f"Teacher added: {teacher.name}")
        return redirect("core:add_teacher")
    return render(request, "core/add_teacher.html", {"form": form, "is_edit": False})


@login_required
@require_http_methods(["GET", "POST"])
def edit_teacher(request, teacher_id):
    teacher = get_object_or_404(Teacher, id=teacher_id)
    initial = {}
    if request.method != "POST":
        subject_ids = list(
            teacher.teachergradesubject_set.values_list("subject_id", flat=True).distinct()
        )
        initial["teacher_subjects"] = subject_ids
    form = TeacherForm(request.POST or None, instance=teacher, initial=initial)
    if request.method == "POST" and form.is_valid():
        form.save()
        subjects = form.cleaned_data.get("teacher_subjects") or []
        _sync_teacher_subjects(teacher, list(subjects))
        messages.success(request, f"Teacher “{teacher.name}” updated.")
        return redirect("core:teacher_detail", teacher_id=teacher.id)
    return render(request, "core/add_teacher.html", {"form": form, "teacher": teacher, "is_edit": True})


def subject_list(request):
    """List all subjects."""
    subjects = Subject.objects.order_by("name")
    return render(request, "core/subject_list.html", {"subjects": subjects})


@login_required
@require_http_methods(["POST"])
def subject_delete(request, subject_id):
    """Delete a subject. Removes it from teacher assignments and student enrollments."""
    subject = get_object_or_404(Subject, id=subject_id)
    name = subject.name
    subject.delete()
    messages.success(request, f"Subject “{name}” has been deleted.")
    return redirect("core:subject_list")


def grade_list(request):
    """List all grades (classes), separated by section: Play to 8th and 9th to 12th."""
    grades_play_to_8 = Grade.objects.filter(section=Grade.SECTION_PLAY_TO_8).order_by("order", "name")
    grades_9th_to_12th = Grade.objects.filter(section=Grade.SECTION_MATRIC_INTER).order_by("order", "name")
    return render(request, "core/grade_list.html", {
        "grades_play_to_8": grades_play_to_8,
        "grades_9th_to_12th": grades_9th_to_12th,
    })


def staff_list(request):
    """List all staff (non-teaching)."""
    staff_list_qs = Staff.objects.order_by("name")
    return render(request, "core/staff_list.html", {"staff_list": staff_list_qs})


@login_required
@require_http_methods(["POST"])
def staff_delete(request, staff_id):
    staff = get_object_or_404(Staff, id=staff_id)
    name = staff.name
    staff.delete()
    messages.success(request, f"Staff “{name}” has been deleted.")
    return redirect("core:staff_list")


@login_required
@require_http_methods(["GET", "POST"])
def add_staff(request):
    form = StaffForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        staff = form.save()
        messages.success(request, f"Staff added: {staff.name}")
        return redirect("core:staff_list")
    return render(request, "core/add_staff.html", {"form": form})


def finance_dashboard(request):
    """Finance overview: fee collection, paid vs unpaid, links to challans."""
    from django.db.models import Sum
    today = date.today()
    total_paid = (
        FeeChallan.objects.filter(paid=True).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    )
    total_unpaid = (
        FeeChallan.objects.filter(paid=False).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    )
    challan_count = FeeChallan.objects.count()
    paid_count = FeeChallan.objects.filter(paid=True).count()
    unpaid_count = FeeChallan.objects.filter(paid=False).count()
    return render(
        request,
        "core/finance_dashboard.html",
        {
            "total_paid": total_paid,
            "total_unpaid": total_unpaid,
            "challan_count": challan_count,
            "paid_count": paid_count,
            "unpaid_count": unpaid_count,
            "today": today,
        },
    )


def exams_page(request):
    """Exams placeholder / info page."""
    return render(request, "core/exams_page.html", {})


def teacher_detail(request, teacher_id):
    """Single teacher detail with assignments and salary info."""
    teacher = get_object_or_404(
        Teacher.objects.prefetch_related(
            "grades",
            "teachergradesubject_set__grade",
            "teachergradesubject_set__subject",
        ),
        id=teacher_id,
    )
    return render(request, "core/teacher_detail.html", {"teacher": teacher})


def student_detail(request, student_id):
    """Single student detail with challans and info."""
    student = get_object_or_404(
        Student.objects.select_related("grade").prefetch_related("subjects", "challans"),
        id=student_id,
    )
    challans = student.challans.order_by("-due_date")[:24]
    return render(request, "core/student_detail.html", {"student": student, "challans": challans})


@login_required
def generate_challan_pdf(request, challan_id):
    try:
        from xhtml2pdf import pisa
    except ImportError:
        return render(
            request,
            "core/pdf_error.html",
            {
                "message": "PDF generation is not available. Install: "
                "python -m pip install xhtml2pdf"
            },
            status=503,
        )

    challan = get_object_or_404(
        FeeChallan.objects.select_related("student", "student__grade"),
        id=challan_id,
    )
    template = get_template("core/fee_challan.html")
    html = template.render({"challan": challan})

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f"attachment; filename=challan_{challan.id}.pdf"
    pisa_status = pisa.CreatePDF(html, dest=response)

    if pisa_status.err:
        logger.exception("PDF generation failed for challan_id=%s", challan_id)
        return render(
            request,
            "core/pdf_error.html",
            {"message": "PDF could not be generated. Please try again or contact support."},
            status=500,
        )
    return response


@login_required
def generate_challan_pdf_bulk(request):
    """Generate a single PDF containing all challans in the current view (respecting filters)."""
    try:
        from xhtml2pdf import pisa
    except ImportError:
        return render(
            request,
            "core/pdf_error.html",
            {
                "message": "PDF generation is not available. Install: "
                "python -m pip install xhtml2pdf"
            },
            status=503,
        )

    # Reuse the same filtering logic as challan_list
    qs = FeeChallan.objects.select_related("student", "student__grade").order_by(
        "student__grade__order", "student__roll_no"
    )
    today = date.today()
    filter_unpaid = request.GET.get("unpaid") == "1"
    filter_month = request.GET.get("month") == "1"
    sel_month = request.GET.get("m")
    sel_year = request.GET.get("y")
    if sel_month and sel_year:
        try:
            m, y = int(sel_month), int(sel_year)
            if 1 <= m <= 12 and 2020 <= y <= 2030:
                qs = qs.filter(due_date__year=y, due_date__month=m)
        except ValueError:
            pass
    filter_paid = request.GET.get("paid") == "1"
    if filter_unpaid:
        qs = qs.filter(paid=False)
    if filter_paid:
        qs = qs.filter(paid=True)
    if filter_month and not (sel_month and sel_year):
        qs = qs.filter(due_date__year=today.year, due_date__month=today.month)

    challans = list(qs)
    if not challans:
        messages.info(request, "There are no challans in the current view to download.")
        return redirect("core:challan_list")

    # 3 challans per page
    challan_chunks = [challans[i:i + 3] for i in range(0, len(challans), 3)]
    template = get_template("core/fee_challan_bulk.html")
    html = template.render({
        "challan_chunks": challan_chunks,
        "today": today,
    })

    response = HttpResponse(content_type="application/pdf")
    filename = "challans_bulk.pdf"
    response["Content-Disposition"] = f"attachment; filename={filename}"
    pisa_status = pisa.CreatePDF(html, dest=response)

    if pisa_status.err:
        logger.exception("Bulk PDF generation failed.")
        return render(
            request,
            "core/pdf_error.html",
            {"message": "Bulk PDF could not be generated. Please try again or contact support."},
            status=500,
        )
    return response


@login_required
@require_http_methods(["GET", "POST"])
def salary_report(request):
    from django.db.models import Sum

    today = date.today()
    # Period for salary: use selected month/year so fee is from challans of that month
    period_year = today.year
    period_month = today.month
    # Prefer GET (filter form) or POST (hidden fields when calculating)
    if request.method == "POST":
        try:
            period_year = int(request.POST.get("period_year", request.GET.get("y") or period_year))
        except (TypeError, ValueError):
            pass
        try:
            period_month = int(request.POST.get("period_month", request.GET.get("m") or period_month))
        except (TypeError, ValueError):
            pass
    if request.GET.get("y"):
        try:
            period_year = int(request.GET["y"])
        except ValueError:
            pass
    if request.GET.get("m"):
        try:
            period_month = int(request.GET["m"])
        except ValueError:
            pass

    play_to_8_teachers = Teacher.objects.filter(
        teacher_type=Teacher.TEACHER_TYPE_PLAY_TO_8,
    ).order_by("name")
    # Subject-wise: fee base = sum of challan amounts for that month (not student.fee_amount)
    subject_assignments = (
        TeacherGradeSubject.objects.select_related("teacher", "grade", "subject")
        .order_by("teacher__name", "grade__order", "subject__name")
    )
    subject_rows = []
    for a in subject_assignments:
        qs = Student.objects.filter(grade=a.grade, subjects=a.subject).prefetch_related("subjects")
        student_count = qs.count()

        fee_total = Decimal("0.00")
        is_arts_subject = (a.subject.name or "").strip().lower() == ARTS_SUBJECT_NAME.lower()
        for student in qs:
            # Use challans for the selected month only (salary according to challans of that month)
            challan_sum = (
                FeeChallan.objects.filter(
                    student=student,
                    due_date__year=period_year,
                    due_date__month=period_month,
                ).aggregate(s=Sum("amount"))["s"]
                or Decimal("0")
            )
            total_fee = challan_sum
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
            else:
                remaining = total_fee - arts_share
                per_subject_fee = remaining / Decimal(non_arts_count)

            fee_total += per_subject_fee

        subject_rows.append(
            {
                "assignment": a,
                "student_count": student_count,
                "fee_total": fee_total,
                "entered_percentage": None,
                "calculated_salary": None,
            }
        )

    # Group 9th–12th by teacher: one row per teacher with total salary (for display)
    # Arts assignments: teacher gets full fee (Rs. 500 per student), so pre-fill their total
    from collections import OrderedDict
    teacher_aggregate = OrderedDict()
    for row in subject_rows:
        t = row["assignment"].teacher
        if t.id not in teacher_aggregate:
            teacher_aggregate[t.id] = {
                "teacher": t,
                "rows": [],
                "total_fee": Decimal("0.00"),
                "total_students": 0,
                "entered_percentage": None,
                "total_calculated_salary": None,
            }
        teacher_aggregate[t.id]["rows"].append(row)
        teacher_aggregate[t.id]["total_fee"] += row["fee_total"]
        teacher_aggregate[t.id]["total_students"] += row["student_count"]
    teacher_rows = list(teacher_aggregate.values())
    # Pre-fill total_calculated_salary for teachers who only teach Arts (full fee per student)
    for trow in teacher_rows:
        arts_total = Decimal("0.00")
        has_non_arts = False
        for row in trow["rows"]:
            is_arts = (row["assignment"].subject.name or "").strip().lower() == ARTS_SUBJECT_NAME.lower()
            if is_arts:
                arts_total += row["fee_total"]
                row["calculated_salary"] = row["fee_total"].quantize(Decimal("0.01"))
            else:
                has_non_arts = True
        if not has_non_arts and arts_total > 0:
            trow["total_calculated_salary"] = arts_total.quantize(Decimal("0.01"))
    # Salary given/not given and saved calculated amount for 9th–12th (from ManualSalaryEntry for this period)
    teacher_ids_9_12 = [trow["teacher"].id for trow in teacher_rows]
    entries_9_12 = ManualSalaryEntry.objects.filter(
        teacher_id__in=teacher_ids_9_12,
        period_year=period_year,
        period_month=period_month,
    )
    paid_9_12 = {e.teacher_id: e.is_paid for e in entries_9_12}
    saved_amount_9_12 = {e.teacher_id: e.amount for e in entries_9_12}
    deduction_9_12 = {
        e.teacher_id: getattr(e, "advance_deduction", Decimal("0"))
        for e in entries_9_12
    }
    for trow in teacher_rows:
        trow["is_paid"] = paid_9_12.get(trow["teacher"].id, False)
        trow["advance_deduction"] = deduction_9_12.get(trow["teacher"].id, Decimal("0"))
        # Keep saved calculated salary so it stays after reload
        if trow["teacher"].id in saved_amount_9_12 and trow["total_calculated_salary"] is None:
            trow["total_calculated_salary"] = saved_amount_9_12[trow["teacher"].id]
        gross = trow.get("total_calculated_salary") or saved_amount_9_12.get(trow["teacher"].id) or Decimal("0")
        trow["net_salary"] = (gross - trow["advance_deduction"]).quantize(Decimal("0.01"))

    # Manual entries for current period (for display)
    manual_entries_play_to_8 = ManualSalaryEntry.objects.filter(
        teacher__isnull=False,
        period_year=period_year,
        period_month=period_month,
    ).select_related("teacher")
    entered_play_to_8 = {e.teacher_id: e.amount for e in manual_entries_play_to_8}
    paid_play_to_8 = {e.teacher_id: e.is_paid for e in manual_entries_play_to_8}
    deduction_play_to_8 = {
        e.teacher_id: getattr(e, "advance_deduction", Decimal("0"))
        for e in manual_entries_play_to_8
    }

    # Play to 8th: 30% academy, 70% divided equally among Play-to-8 teachers (from paid fee challans this month)
    play_to_8_grade_ids = list(
        Grade.objects.filter(section=Grade.SECTION_PLAY_TO_8).values_list("id", flat=True)
    )
    # Total Play–8th fee for the month (salary does NOT depend on whether students paid)
    play_to_8_fee_total = (
        FeeChallan.objects.filter(
            due_date__year=period_year,
            due_date__month=period_month,
            student__grade_id__in=play_to_8_grade_ids,
        )
        .aggregate(s=Sum("amount"))["s"]
        or Decimal("0")
    )
    play_to_8_academy_share = (play_to_8_fee_total * ACADEMY_FEE_SHARE).quantize(Decimal("0.01"))
    play_to_8_teachers_pool = (play_to_8_fee_total * TEACHER_FEE_SHARE).quantize(Decimal("0.01"))

    # 9th–12th / 2nd Year: total fee for the month and academy share (30% / 70% same as Play-to-8)
    grade_9_to_12_ids = list(
        Grade.objects.filter(section=Grade.SECTION_MATRIC_INTER).values_list("id", flat=True)
    )
    fee_total_9_to_12 = (
        FeeChallan.objects.filter(
            due_date__year=period_year,
            due_date__month=period_month,
            student__grade_id__in=grade_9_to_12_ids,
        )
        .aggregate(s=Sum("amount"))["s"]
        or Decimal("0")
    )
    academy_share_9_to_12 = (fee_total_9_to_12 * ACADEMY_FEE_SHARE).quantize(Decimal("0.01"))
    teachers_pool_9_to_12 = (fee_total_9_to_12 * TEACHER_FEE_SHARE).quantize(Decimal("0.01"))

    # Combined (both sections): total fee, academy share, teachers pool
    total_fee_combined = (play_to_8_fee_total + fee_total_9_to_12).quantize(Decimal("0.01"))
    academy_share_combined = (play_to_8_academy_share + academy_share_9_to_12).quantize(Decimal("0.01"))
    teachers_pool_combined = (play_to_8_teachers_pool + teachers_pool_9_to_12).quantize(Decimal("0.01"))

    # Academy spendings (from academy share) for this month
    academy_expense, _ = AcademyMonthlyExpense.objects.get_or_create(
        period_month=period_month,
        period_year=period_year,
        defaults={
            "principal_charges": Decimal("0"),
            "bills": Decimal("0"),
            "ink_charges": Decimal("0"),
            "pages_charges": Decimal("0"),
            "other_charges": Decimal("0"),
        },
    )
    total_spendings = academy_expense.total_spendings()
    remaining_academy = (academy_share_combined - total_spendings).quantize(Decimal("0.01"))

    # Weighting: in this setup, full Play–8th class teachers get double share vs a math-only Play–8th teacher (e.g. Umair).
    weights = {}
    total_weight = Decimal("0")
    for t in play_to_8_teachers:
        # Default weight 2 for full Play–8th teachers
        w = Decimal("2")
        # If this is the math-only Play–8th teacher (e.g. Umair), give a smaller weight
        if "umair" in (t.name or "").lower():
            w = Decimal("1")
        weights[t.id] = w
        total_weight += w
    if total_weight <= 0:
        total_weight = Decimal("1")
    play_to_8_with_amounts = []
    for t in play_to_8_teachers:
        teacher_grade_ids = list(t.grades.values_list("id", flat=True))
        student_count = (
            Student.objects.filter(grade_id__in=teacher_grade_ids).count()
            if teacher_grade_ids
            else 0
        )
        calc_sal = (
            (play_to_8_teachers_pool * weights.get(t.id, Decimal("1")) / total_weight).quantize(Decimal("0.01"))
            if play_to_8_teachers_pool > 0
            else Decimal("0.00")
        )
        amt_entered = entered_play_to_8.get(t.id)
        ded = deduction_play_to_8.get(t.id, Decimal("0"))
        # Always show salary: use stored amount if > 0, else calculated (so "Given/Pending" shows amount)
        effective_gross = (
            amt_entered if (amt_entered is not None and amt_entered > 0) else calc_sal
        )
        net = (effective_gross - ded).quantize(Decimal("0.01"))
        play_to_8_with_amounts.append({
            "teacher": t,
            "student_count": student_count,
            "amount_entered": amt_entered,
            "amount_display": effective_gross,
            "advance_deduction": ded,
            "net_salary": net,
            "is_paid": paid_play_to_8.get(t.id, False),
            "calculated_salary": calc_sal,
        })
    staff_with_amounts = []  # Staff section removed; keep for template compatibility

    if request.method == "POST":
        try:
            period_month = int(request.POST.get("period_month", period_month))
            period_year = int(request.POST.get("period_year", period_year))
        except (TypeError, ValueError):
            pass
        # Re-load academy expense in case period was changed from POST
        academy_expense, _ = AcademyMonthlyExpense.objects.get_or_create(
            period_month=period_month,
            period_year=period_year,
            defaults={
                "principal_charges": Decimal("0"),
                "bills": Decimal("0"),
                "ink_charges": Decimal("0"),
                "pages_charges": Decimal("0"),
                "other_charges": Decimal("0"),
            },
        )
        total_spendings = academy_expense.total_spendings()
        remaining_academy = (academy_share_combined - total_spendings).quantize(Decimal("0.01"))

        if "save_academy_expenses" in request.POST:
            def _parse_decimal(name, default=Decimal("0")):
                val = (request.POST.get(name) or "").strip()
                try:
                    return Decimal(val) if val else default
                except Exception:
                    return default

            academy_expense.principal_charges = _parse_decimal("principal_charges")
            academy_expense.bills = _parse_decimal("bills")
            academy_expense.ink_charges = _parse_decimal("ink_charges")
            academy_expense.pages_charges = _parse_decimal("pages_charges")
            academy_expense.other_charges = _parse_decimal("other_charges")
            academy_expense.notes = (request.POST.get("academy_expense_notes") or "")[:255]
            academy_expense.save()
            messages.success(request, "Academy spendings saved.")
            return redirect(request.path + f"?y={period_year}&m={period_month}")

        # Use button names to detect action (avoids nested-form sending wrong "action")
        # Check explicit button actions first so "Mark given/not given" wins over form-hidden action
        if "mark_salary_given" in request.POST:
            teacher_id = request.POST.get("mark_salary_given")
            if teacher_id:
                try:
                    teacher = Teacher.objects.get(id=int(teacher_id))
                    # Use current row amount so "Given" shows correct amount on salary and records pages
                    amount_to_save = Decimal("0")
                    if teacher.teacher_type == Teacher.TEACHER_TYPE_PLAY_TO_8:
                        for row in play_to_8_with_amounts:
                            if row["teacher"].id == teacher.id:
                                # Use stored amount only if > 0, else use calculated so we don't save 0
                                ae = row.get("amount_entered")
                                amount_to_save = (
                                    ae if (ae is not None and ae > 0) else (row.get("calculated_salary") or Decimal("0"))
                                )
                                break
                    else:
                        # 9th–12th / subject-wise: use calculated or saved amount
                        for trow in teacher_rows:
                            if trow["teacher"].id == teacher.id:
                                amount_to_save = (
                                    trow.get("total_calculated_salary")
                                    or saved_amount_9_12.get(teacher.id)
                                    or Decimal("0")
                                )
                                break
                    entry, created = ManualSalaryEntry.objects.get_or_create(
                        teacher=teacher,
                        period_month=period_month,
                        period_year=period_year,
                        defaults={"amount": amount_to_save, "notes": ""},
                    )
                    if not created and entry.amount == 0 and amount_to_save > 0:
                        entry.amount = amount_to_save
                    entry.is_paid = True
                    entry.save()
                    messages.success(request, f"Marked salary as given for {teacher.name}.")
                except (Teacher.DoesNotExist, ValueError):
                    pass
            return redirect(request.path + f"?y={period_year}&m={period_month}")

        elif "mark_salary_not_given" in request.POST:
            teacher_id = request.POST.get("mark_salary_not_given")
            if teacher_id:
                try:
                    teacher = Teacher.objects.get(id=int(teacher_id))
                    entry = ManualSalaryEntry.objects.filter(
                        teacher=teacher,
                        period_month=period_month,
                        period_year=period_year,
                    ).first()
                    if entry:
                        entry.is_paid = False
                        entry.save()
                        messages.success(request, f"Marked salary as not given for {teacher.name}.")
                except (Teacher.DoesNotExist, ValueError):
                    pass
            return redirect(request.path + f"?y={period_year}&m={period_month}")

        elif "calc_subject_wise" in request.POST:
            # Arts teacher gets full Rs. 500 per student; others use entered % of their fee share
            for trow in teacher_rows:
                pct_key = f"pct_t{trow['teacher'].id}"
                pct_val = (request.POST.get(pct_key) or "").strip()
                try:
                    pct = Decimal(pct_val) if pct_val else None
                except Exception:
                    pct = None
                if pct is not None and pct < 0:
                    pct = None
                trow["entered_percentage"] = pct
                total_sal = Decimal("0.00")
                for row in trow["rows"]:
                    is_arts = (row["assignment"].subject.name or "").strip().lower() == ARTS_SUBJECT_NAME.lower()
                    if is_arts:
                        # Arts: teacher gets full fee (Rs. 500 per student)
                        row["entered_percentage"] = None
                        row["calculated_salary"] = row["fee_total"].quantize(Decimal("0.01"))
                    else:
                        row["entered_percentage"] = pct
                        if pct is not None:
                            row["calculated_salary"] = (row["fee_total"] * (pct / Decimal("100"))).quantize(Decimal("0.01"))
                        else:
                            row["calculated_salary"] = None
                    if row.get("calculated_salary") is not None:
                        total_sal += row["calculated_salary"]
                # Always set a number after calculation so the column shows (e.g. Rs. 0) instead of "—"
                trow["total_calculated_salary"] = (total_sal if total_sal else Decimal("0.00")).quantize(Decimal("0.01"))

            # Save calculated salaries and deductions so they stay when you reload
            for trow in teacher_rows:
                amt = trow.get("total_calculated_salary")
                ded_key = f"deduction_t{trow['teacher'].id}"
                try:
                    ded = Decimal((request.POST.get(ded_key) or "").strip() or "0")
                except Exception:
                    ded = Decimal("0")
                if ded < 0:
                    ded = Decimal("0")
                if amt is not None:
                    entry, created = ManualSalaryEntry.objects.get_or_create(
                        teacher=trow["teacher"],
                        period_month=period_month,
                        period_year=period_year,
                        defaults={"amount": amt, "advance_deduction": ded, "notes": "", "is_paid": False},
                    )
                    if not created:
                        entry.amount = amt
                        entry.advance_deduction = ded
                        entry.save(update_fields=["amount", "advance_deduction"])
            messages.success(request, "Subject-wise salaries calculated and saved.")
            _month_names = ["", "January", "February", "March", "April", "May", "June",
                            "July", "August", "September", "October", "November", "December"]
            month_options = [(i, _month_names[i]) for i in range(1, 13)]
            period_month_name = _month_names[period_month] if 1 <= period_month <= 12 else ""
            return render(
                request,
                "core/salary_report.html",
                {
                    "play_to_8_with_amounts": play_to_8_with_amounts,
                    "play_to_8_fee_total": play_to_8_fee_total,
                    "play_to_8_academy_share": play_to_8_academy_share,
                    "play_to_8_teachers_pool": play_to_8_teachers_pool,
                    "fee_total_9_to_12": fee_total_9_to_12,
                    "academy_share_9_to_12": academy_share_9_to_12,
                    "teachers_pool_9_to_12": teachers_pool_9_to_12,
                    "total_fee_combined": total_fee_combined,
                    "academy_share_combined": academy_share_combined,
                    "teachers_pool_combined": teachers_pool_combined,
                    "academy_expense": academy_expense,
                    "total_spendings": total_spendings,
                    "remaining_academy": remaining_academy,
                    "subject_rows": subject_rows,
                    "teacher_rows": teacher_rows,
                    "staff_with_amounts": staff_with_amounts,
                    "period_year": period_year,
                    "period_month": period_month,
                    "period_month_name": period_month_name,
                    "month_choices": list(range(1, 13)),
                    "month_options": month_options,
                },
            )

        elif "save_play_to_8" in request.POST or request.POST.get("action") == "save_play_to_8":
            notes = request.POST.get("notes_play_to_8", "")[:255]
            for t in play_to_8_teachers:
                key = f"amount_t{t.id}"
                val = (request.POST.get(key) or "").strip()
                ded_key = f"deduction_t{t.id}"
                ded_val = (request.POST.get(ded_key) or "").strip()
                try:
                    ded = Decimal(ded_val) if ded_val else Decimal("0")
                except Exception:
                    ded = Decimal("0")
                if ded < 0:
                    ded = Decimal("0")
                if val == "":
                    # Still save deduction if entry exists
                    entry = ManualSalaryEntry.objects.filter(
                        teacher=t,
                        period_month=period_month,
                        period_year=period_year,
                    ).first()
                    if entry:
                        entry.advance_deduction = ded
                        entry.notes = notes
                        entry.save(update_fields=["advance_deduction", "notes"])
                    continue
                try:
                    amt = Decimal(val)
                except Exception:
                    continue
                if amt < 0:
                    continue
                entry, created = ManualSalaryEntry.objects.get_or_create(
                    teacher=t,
                    period_month=period_month,
                    period_year=period_year,
                    defaults={"amount": amt, "advance_deduction": ded, "notes": notes},
                )
                if not created:
                    entry.amount = amt
                    entry.advance_deduction = ded
                    entry.notes = notes
                    entry.save()
            messages.success(request, "Play to 8th salary entries saved.")
            return redirect(request.path + f"?y={period_year}&m={period_month}")

        elif "save_deductions_9_12" in request.POST:
            for trow in teacher_rows:
                tid = trow["teacher"].id
                ded_key = f"deduction_t{tid}"
                ded_val = (request.POST.get(ded_key) or "").strip()
                try:
                    ded = Decimal(ded_val) if ded_val else Decimal("0")
                except Exception:
                    ded = Decimal("0")
                if ded < 0:
                    ded = Decimal("0")
                entry = ManualSalaryEntry.objects.filter(
                    teacher=trow["teacher"],
                    period_month=period_month,
                    period_year=period_year,
                ).first()
                if entry:
                    entry.advance_deduction = ded
                    entry.save(update_fields=["advance_deduction"])
                else:
                    ManualSalaryEntry.objects.create(
                        teacher=trow["teacher"],
                        period_month=period_month,
                        period_year=period_year,
                        amount=Decimal("0"),
                        advance_deduction=ded,
                    )
            messages.success(request, "9th–12th deductions saved.")
            return redirect(request.path + f"?y={period_year}&m={period_month}")

    _month_names = ["", "January", "February", "March", "April", "May", "June",
                    "July", "August", "September", "October", "November", "December"]
    month_options = [(i, _month_names[i]) for i in range(1, 13)]
    period_month_name = _month_names[period_month] if 1 <= period_month <= 12 else ""

    return render(
        request,
        "core/salary_report.html",
        {
            "play_to_8_with_amounts": play_to_8_with_amounts,
            "play_to_8_fee_total": play_to_8_fee_total,
            "play_to_8_academy_share": play_to_8_academy_share,
            "play_to_8_teachers_pool": play_to_8_teachers_pool,
            "fee_total_9_to_12": fee_total_9_to_12,
            "academy_share_9_to_12": academy_share_9_to_12,
            "teachers_pool_9_to_12": teachers_pool_9_to_12,
            "total_fee_combined": total_fee_combined,
            "academy_share_combined": academy_share_combined,
            "teachers_pool_combined": teachers_pool_combined,
            "academy_expense": academy_expense,
            "total_spendings": total_spendings,
            "remaining_academy": remaining_academy,
            "subject_rows": subject_rows,
            "teacher_rows": teacher_rows,
            "staff_with_amounts": staff_with_amounts,
            "period_year": period_year,
            "period_month": period_month,
            "period_month_name": period_month_name,
            "month_choices": list(range(1, 13)),
            "month_options": month_options,
        },
    )


@login_required
def monthly_records(request):
    """Monthly records: fee (challans) paid/pending and salary given/pending for a selected month."""
    from django.db.models import Sum

    today = date.today()
    period_year = today.year
    period_month = today.month
    if request.GET.get("y"):
        try:
            period_year = int(request.GET["y"])
        except ValueError:
            pass
    if request.GET.get("m"):
        try:
            period_month = int(request.GET["m"])
        except ValueError:
            pass

    # Challans for this month (by due_date)
    challans_qs = (
        FeeChallan.objects.filter(
            due_date__year=period_year,
            due_date__month=period_month,
        )
        .select_related("student", "student__grade")
        .order_by("student__grade__order", "student__roll_no")
    )
    challans_list = list(challans_qs)
    fee_paid_count = sum(1 for c in challans_list if c.paid)
    fee_unpaid_count = len(challans_list) - fee_paid_count
    fee_paid_sum = sum(c.amount for c in challans_list if c.paid)
    fee_pending_sum = sum(c.amount for c in challans_list if not c.paid)

    # Salary entries for this month (teachers + staff)
    salary_entries = ManualSalaryEntry.objects.filter(
        period_year=period_year,
        period_month=period_month,
    ).select_related("teacher", "staff")

    # Play-to-8 teachers: all such teachers, with entry if exists; show calculated salary when stored is 0
    play_to_8_teachers = Teacher.objects.filter(
        teacher_type=Teacher.TEACHER_TYPE_PLAY_TO_8,
    ).order_by("name")
    teacher_entry_map = {e.teacher_id: e for e in salary_entries if e.teacher_id}
    # Compute Play-to-8 pool and weights (same as salary_report) so we can show salary when amount is 0
    play_to_8_grade_ids = list(
        Grade.objects.filter(section=Grade.SECTION_PLAY_TO_8).values_list("id", flat=True)
    )
    play_to_8_fee_total = (
        FeeChallan.objects.filter(
            due_date__year=period_year,
            due_date__month=period_month,
            student__grade_id__in=play_to_8_grade_ids,
        )
        .aggregate(s=Sum("amount"))["s"]
        or Decimal("0")
    )
    play_to_8_teachers_pool = (play_to_8_fee_total * TEACHER_FEE_SHARE).quantize(Decimal("0.01"))
    weights = {}
    total_weight = Decimal("0")
    for t in play_to_8_teachers:
        w = Decimal("2")
        if "umair" in (t.name or "").lower():
            w = Decimal("1")
        weights[t.id] = w
        total_weight += w
    if total_weight <= 0:
        total_weight = Decimal("1")
    salary_play_to_8 = []
    for t in play_to_8_teachers:
        entry = teacher_entry_map.get(t.id)
        calc_sal = (
            (play_to_8_teachers_pool * weights.get(t.id, Decimal("1")) / total_weight).quantize(Decimal("0.01"))
            if play_to_8_teachers_pool > 0
            else Decimal("0.00")
        )
        # Show stored amount if > 0, else show calculated so report always shows the salary
        amount = entry.amount if (entry and entry.amount and entry.amount > 0) else calc_sal
        salary_play_to_8.append({
            "teacher": t,
            "amount": amount,
            "is_paid": entry.is_paid if entry else False,
        })

    # 9th–12th teachers: all subject-wise teachers, with entry if exists
    teachers_9_12 = Teacher.objects.filter(
        teacher_type=Teacher.TEACHER_TYPE_SUBJECT_WISE,
    ).order_by("name")
    salary_9_to_12 = []
    for t in teachers_9_12:
        entry = teacher_entry_map.get(t.id)
        salary_9_to_12.append({
            "teacher": t,
            "amount": entry.amount if entry else None,
            "is_paid": entry.is_paid if entry else False,
        })

    # Staff with salary entries this month
    staff_entries = [e for e in salary_entries if e.staff_id]
    staff_with_salary = [{"staff": e.staff, "amount": e.amount, "is_paid": e.is_paid} for e in staff_entries]

    # Months that have any data (for quick selector)
    from django.db.models.functions import ExtractMonth, ExtractYear
    months_with_challans = (
        FeeChallan.objects.annotate(
            y=ExtractYear("due_date"),
            m=ExtractMonth("due_date"),
        )
        .values_list("y", "m")
        .distinct()
        .order_by("-y", "-m")
    )
    months_with_salary = (
        ManualSalaryEntry.objects.values_list("period_year", "period_month")
        .distinct()
        .order_by("-period_year", "-period_month")
    )
    all_months = sorted(
        set(months_with_challans) | set(months_with_salary),
        key=lambda x: (x[0], x[1]),
        reverse=True,
    )[:24]

    month_names = [
        "", "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ]
    period_month_name = month_names[period_month] if 1 <= period_month <= 12 else ""
    month_options = [(i, month_names[i]) for i in range(1, 13)]

    # Report summary: totals and counts for overview
    total_students_with_challans = len(set(c.student_id for c in challans_list))
    total_fee_this_month = (
        Decimal(str(fee_paid_sum)) + Decimal(str(fee_pending_sum))
    ).quantize(Decimal("0.01"))

    def _dec(v):
        return Decimal(str(v)).quantize(Decimal("0.01"))

    # Academy share and spending for this month
    academy_expense, _ = AcademyMonthlyExpense.objects.get_or_create(
        period_month=period_month,
        period_year=period_year,
        defaults={
            "principal_charges": Decimal("0"),
            "bills": Decimal("0"),
            "ink_charges": Decimal("0"),
            "pages_charges": Decimal("0"),
            "other_charges": Decimal("0"),
        },
    )
    academy_share_this_month = (total_fee_this_month * ACADEMY_FEE_SHARE).quantize(Decimal("0.01"))
    total_spendings = _dec(academy_expense.total_spendings())
    remaining_academy = _dec(academy_share_this_month - total_spendings)

    salary_given_count_play_to_8 = sum(1 for x in salary_play_to_8 if x["is_paid"])
    salary_given_sum_play_to_8 = _dec(
        sum((x["amount"] or Decimal("0")) for x in salary_play_to_8 if x["is_paid"])
    )
    salary_pending_count_play_to_8 = sum(1 for x in salary_play_to_8 if not x["is_paid"])
    salary_pending_sum_play_to_8 = _dec(
        sum((x["amount"] or Decimal("0")) for x in salary_play_to_8 if not x["is_paid"])
    )

    salary_given_count_9_to_12 = sum(1 for x in salary_9_to_12 if x["is_paid"])
    salary_given_sum_9_to_12 = _dec(
        sum((x["amount"] or Decimal("0")) for x in salary_9_to_12 if x["is_paid"])
    )
    salary_pending_count_9_to_12 = sum(1 for x in salary_9_to_12 if not x["is_paid"])
    salary_pending_sum_9_to_12 = _dec(
        sum((x["amount"] or Decimal("0")) for x in salary_9_to_12 if not x["is_paid"])
    )

    salary_given_count_staff = sum(1 for x in staff_with_salary if x["is_paid"])
    salary_given_sum_staff = _dec(sum(x["amount"] for x in staff_with_salary if x["is_paid"]))
    salary_pending_count_staff = sum(1 for x in staff_with_salary if not x["is_paid"])
    salary_pending_sum_staff = _dec(
        sum(x["amount"] for x in staff_with_salary if not x["is_paid"])
    )

    salary_given_count_total = (
        salary_given_count_play_to_8 + salary_given_count_9_to_12 + salary_given_count_staff
    )
    salary_given_sum_total = _dec(
        salary_given_sum_play_to_8 + salary_given_sum_9_to_12 + salary_given_sum_staff
    )
    salary_pending_count_total = (
        salary_pending_count_play_to_8 + salary_pending_count_9_to_12 + salary_pending_count_staff
    )
    salary_pending_sum_total = _dec(
        salary_pending_sum_play_to_8 + salary_pending_sum_9_to_12 + salary_pending_sum_staff
    )
    salary_given_count_9_12_and_staff = salary_given_count_9_to_12 + salary_given_count_staff
    salary_given_sum_9_12_and_staff = _dec(
        salary_given_sum_9_to_12 + salary_given_sum_staff
    )
    salary_pending_count_9_12_and_staff = salary_pending_count_9_to_12 + salary_pending_count_staff
    salary_pending_sum_9_12_and_staff = _dec(
        salary_pending_sum_9_to_12 + salary_pending_sum_staff
    )

    return render(
        request,
        "core/monthly_records.html",
        {
            "period_year": period_year,
            "period_month": period_month,
            "period_month_name": period_month_name,
            "month_options": month_options,
            "all_months": all_months,
            "challans_list": challans_list,
            "fee_paid_count": fee_paid_count,
            "fee_unpaid_count": fee_unpaid_count,
            "fee_paid_sum": fee_paid_sum,
            "fee_pending_sum": fee_pending_sum,
            "total_students_with_challans": total_students_with_challans,
            "total_fee_this_month": total_fee_this_month,
            "salary_play_to_8": salary_play_to_8,
            "salary_9_to_12": salary_9_to_12,
            "staff_with_salary": staff_with_salary,
            "salary_given_count_play_to_8": salary_given_count_play_to_8,
            "salary_given_sum_play_to_8": salary_given_sum_play_to_8,
            "salary_pending_count_play_to_8": salary_pending_count_play_to_8,
            "salary_pending_sum_play_to_8": salary_pending_sum_play_to_8,
            "salary_given_count_9_to_12": salary_given_count_9_to_12,
            "salary_given_sum_9_to_12": salary_given_sum_9_to_12,
            "salary_pending_count_9_to_12": salary_pending_count_9_to_12,
            "salary_pending_sum_9_to_12": salary_pending_sum_9_to_12,
            "salary_given_count_staff": salary_given_count_staff,
            "salary_given_sum_staff": salary_given_sum_staff,
            "salary_pending_count_staff": salary_pending_count_staff,
            "salary_pending_sum_staff": salary_pending_sum_staff,
            "salary_given_count_total": salary_given_count_total,
            "salary_given_sum_total": salary_given_sum_total,
            "salary_pending_count_total": salary_pending_count_total,
            "salary_pending_sum_total": salary_pending_sum_total,
            "salary_given_count_9_12_and_staff": salary_given_count_9_12_and_staff,
            "salary_given_sum_9_12_and_staff": salary_given_sum_9_12_and_staff,
            "salary_pending_count_9_12_and_staff": salary_pending_count_9_12_and_staff,
            "salary_pending_sum_9_12_and_staff": salary_pending_sum_9_12_and_staff,
            "academy_expense": academy_expense,
            "academy_share_this_month": academy_share_this_month,
            "total_spendings": total_spendings,
            "remaining_academy": remaining_academy,
        },
    )
