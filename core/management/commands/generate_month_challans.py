from datetime import date

from django.core.management.base import BaseCommand

from core.models import Student, FeeChallan


class Command(BaseCommand):
    help = (
        "Generate fee challans for a given month/year for all students who "
        "do not already have a challan in that month.\n"
        "Run this (e.g. via Task Scheduler/cron) on the 1st of every month."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--year",
            type=int,
            help="Target year (default: current year)",
        )
        parser.add_argument(
            "--month",
            type=int,
            choices=range(1, 13),
            help="Target month 1–12 (default: current month)",
        )

    def handle(self, *args, **options):
        today = date.today()
        year = options["year"] or today.year
        month = options["month"] or today.month

        try:
            due = date(year, month, 15)
        except ValueError:
            self.stderr.write(self.style.ERROR("Invalid year/month combination."))
            return

        self.stdout.write(
            f"Generating challans for {due.strftime('%B %Y')} (due date {due.isoformat()})…"
        )

        created = 0
        skipped = 0
        for student in Student.objects.select_related("grade").all():
            challan, was_created = FeeChallan.objects.get_or_create(
                student=student,
                due_date=due,
                defaults={
                    "amount": student.fee_amount,
                    "paid": False,
                },
            )
            if was_created:
                created += 1
            else:
                skipped += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Created {created} challan(s), skipped {skipped} existing."
            )
        )

