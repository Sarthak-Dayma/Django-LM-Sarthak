from datetime import datetime

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from django_ledger.models import RecurringTransactionModel


class Command(BaseCommand):
    help = 'Post all active recurring transactions due today (or before today).'

    def add_arguments(self, parser):
        parser.add_argument('--date', dest='run_date', help='Run due schedules through YYYY-MM-DD (defaults to today).')

    def handle(self, *args, **options):
        run_date = timezone.localdate()
        if options.get('run_date'):
            try:
                run_date = datetime.strptime(options['run_date'], '%Y-%m-%d').date()
            except ValueError as exc:
                raise CommandError('--date must use YYYY-MM-DD format.') from exc
        count = 0
        schedules = RecurringTransactionModel.objects.filter(
            is_active=True, next_run__lte=run_date
        ).select_related('ledger')
        for schedule in schedules:
            # Catch up missed occurrences, preserving one journal entry per occurrence.
            while schedule.is_active and schedule.next_run <= run_date:
                try:
                    entry = schedule.run_once(run_date=run_date)
                except ValidationError as exc:
                    self.stderr.write(self.style.ERROR(f'{schedule.pk}: {exc}'))
                    break
                if entry:
                    count += 1
                schedule.refresh_from_db()
        self.stdout.write(self.style.SUCCESS(f'Posted {count} recurring journal entries.'))
