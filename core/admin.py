from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django import forms
from .models import (
    AcademyMonthlyExpense,
    Grade,
    Subject,
    Teacher,
    TeacherGradeSubject,
    Student,
    Staff,
    ManualSalaryEntry,
    FeeChallan,
)


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("name", "section", "order")
    list_editable = ("order",)
    list_filter = ("section",)
    ordering = ("order", "name")
    search_fields = ("name",)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


class TeacherGradeSubjectInline(admin.TabularInline):
    model = TeacherGradeSubject
    extra = 0
    autocomplete_fields = ("grade", "subject")
    verbose_name = "Grade–Subject–Percentage"
    verbose_name_plural = "Grade–Subject–Percentage (9th to 12th)"


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ("name", "teacher_type", "phone", "email")
    list_filter = ("teacher_type",)
    search_fields = ("name", "email", "phone")
    filter_horizontal = ("grades",)
    inlines = [TeacherGradeSubjectInline]

    def get_inlines(self, request, obj=None):
        # Show subject % inline when editing a subject-wise teacher (or when adding, so they can set after first save)
        if obj is None:
            return [TeacherGradeSubjectInline]
        if obj.teacher_type == Teacher.TEACHER_TYPE_SUBJECT_WISE:
            return [TeacherGradeSubjectInline]
        return []


class FeeChallanInline(admin.TabularInline):
    model = FeeChallan
    extra = 0
    readonly_fields = ("created_at",)
    fields = ("amount", "due_date", "paid", "created_at")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("roll_no", "first_name", "last_name", "grade", "fee_amount", "admission_date", "phone")
    list_filter = ("grade", "grade__section")
    search_fields = ("first_name", "last_name", "roll_no", "guardian_name", "phone")
    readonly_fields = ("admission_date",)
    inlines = [FeeChallanInline]
    list_select_related = ("grade",)


@admin.register(Staff)
class StaffAdmin(admin.ModelAdmin):
    list_display = ("name", "role", "phone", "email")
    search_fields = ("name", "role", "email", "phone")


@admin.register(AcademyMonthlyExpense)
class AcademyMonthlyExpenseAdmin(admin.ModelAdmin):
    list_display = ("period_year", "period_month", "principal_charges", "bills", "ink_charges", "pages_charges", "other_charges", "total_spendings_display", "notes")
    list_editable = ("principal_charges", "bills", "ink_charges", "pages_charges", "other_charges")
    list_filter = ("period_year", "period_month")
    ordering = ("-period_year", "-period_month")

    @admin.display(description="Total")
    def total_spendings_display(self, obj):
        return f"Rs. {obj.total_spendings()}"


@admin.register(ManualSalaryEntry)
class ManualSalaryEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "get_recipient", "amount", "period_year", "period_month", "notes", "created_at")
    list_filter = ("period_year", "period_month")
    search_fields = ("teacher__name", "staff__name", "notes")
    list_select_related = ("teacher", "staff")
    ordering = ("-period_year", "-period_month")

    @admin.display(description="Recipient")
    def get_recipient(self, obj):
        if obj.teacher_id:
            return f"Teacher: {obj.teacher.name}"
        if obj.staff_id:
            return f"Staff: {obj.staff.name}"
        return "—"


@admin.register(FeeChallan)
class FeeChallanAdmin(admin.ModelAdmin):
    list_display = ("id", "student_link", "amount", "due_date", "paid", "created_at", "download_pdf_link")
    list_filter = ("paid", "due_date")
    search_fields = ("student__first_name", "student__last_name", "student__roll_no")
    list_select_related = ("student", "student__grade")
    readonly_fields = ("created_at",)
    date_hierarchy = "due_date"

    @admin.display(description="Student")
    def student_link(self, obj):
        url = reverse("admin:core_student_change", args=[obj.student_id])
        return format_html('<a href="{}">{}</a>', url, obj.student)

    @admin.display(description="PDF")
    def download_pdf_link(self, obj):
        url = reverse("core:challan_pdf", args=[obj.id])
        return format_html('<a href="{}" target="_blank">Download PDF</a>', url)
