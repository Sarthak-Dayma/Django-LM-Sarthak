from datetime import date

from django.test import SimpleTestCase

from django_ledger.models import RecurringTransactionModel


class RecurringScheduleDateTests(SimpleTestCase):
    def test_monthly_schedule_clamps_to_last_day_of_short_month(self):
        schedule = RecurringTransactionModel(frequency=RecurringTransactionModel.MONTHLY)
        self.assertEqual(schedule._next_date(date(2026, 1, 31)), date(2026, 2, 28))

    def test_quarterly_schedule_advances_three_months(self):
        schedule = RecurringTransactionModel(frequency=RecurringTransactionModel.QUARTERLY)
        self.assertEqual(schedule._next_date(date(2026, 1, 15)), date(2026, 4, 15))

    def test_yearly_schedule_handles_leap_day(self):
        schedule = RecurringTransactionModel(frequency=RecurringTransactionModel.YEARLY)
        self.assertEqual(schedule._next_date(date(2024, 2, 29)), date(2025, 2, 28))

    def test_weekly_schedule_advances_seven_days(self):
        schedule = RecurringTransactionModel(frequency=RecurringTransactionModel.WEEKLY)
        self.assertEqual(schedule._next_date(date(2026, 12, 22)), date(2026, 12, 29))
