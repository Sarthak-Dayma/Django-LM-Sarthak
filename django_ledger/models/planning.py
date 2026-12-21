"""Budgeting, internal transfers and recurring journal templates.

These models extend Django Ledger without bypassing its double-entry ledger.
All posted money movement is represented by a balanced JournalEntryModel.
"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class BudgetModel(models.Model):
    """A budget for one account over a defined date range."""
    PERIOD_MONTHLY = 'monthly'
    PERIOD_QUARTERLY = 'quarterly'
    PERIOD_ANNUAL = 'annual'
    PERIOD_CUSTOM = 'custom'
    PERIOD_CHOICES = [
        (PERIOD_MONTHLY, _('Monthly')),
        (PERIOD_QUARTERLY, _('Quarterly')),
        (PERIOD_ANNUAL, _('Annual')),
        (PERIOD_CUSTOM, _('Custom')),
    ]

    entity = models.ForeignKey('django_ledger.EntityModel', on_delete=models.CASCADE, related_name='budgets')
    account = models.ForeignKey('django_ledger.AccountModel', on_delete=models.PROTECT, related_name='budgets')
    name = models.CharField(max_length=120)
    period = models.CharField(max_length=12, choices=PERIOD_CHOICES, default=PERIOD_MONTHLY)
    start_date = models.DateField()
    end_date = models.DateField()
    amount = models.DecimalField(max_digits=20, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-start_date', 'name')
        indexes = [models.Index(fields=('entity', 'start_date', 'end_date'), name='djl_budget_entity_dates')]

    def clean(self):
        super().clean()
        if self.account_id and self.entity_id:
            account_entity_id = getattr(getattr(self.account, 'coa_model', None), 'entity_id', None)
            if account_entity_id and account_entity_id != self.entity_id:
                raise ValidationError({'account': _('The account must belong to the selected entity.')})
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': _('End date must be on or after start date.')})
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({'amount': _('Budget amount must be greater than zero.')})

    @property
    def actual_spend(self):
        """Net debit activity on this account in the budget window."""
        from django_ledger.models import TransactionModel
        totals = TransactionModel.objects.filter(
            account=self.account,
            journal_entry__ledger__entity=self.entity,
            journal_entry__posted=True,
            journal_entry__ledger__posted=True,
            journal_entry__timestamp__date__gte=self.start_date,
            journal_entry__timestamp__date__lte=self.end_date,
        ).aggregate(
            debits=Sum('amount', filter=models.Q(tx_type='debit')),
            credits=Sum('amount', filter=models.Q(tx_type='credit')),
        )
        return (totals['debits'] or Decimal('0')) - (totals['credits'] or Decimal('0'))

    @property
    def remaining(self):
        return self.amount - self.actual_spend

    @property
    def utilization_percent(self):
        if not self.amount:
            return Decimal('0')
        return (self.actual_spend / self.amount * Decimal('100')).quantize(Decimal('0.01'))

    def __str__(self):
        return f'{self.name} ({self.start_date} – {self.end_date})'


class TransferModel(models.Model):
    """An internal account-to-account transfer posted as a balanced journal entry."""
    STATUS_DRAFT = 'draft'
    STATUS_POSTED = 'posted'
    STATUS_CHOICES = [(STATUS_DRAFT, _('Draft')), (STATUS_POSTED, _('Posted'))]

    entity = models.ForeignKey('django_ledger.EntityModel', on_delete=models.CASCADE, related_name='transfers')
    ledger = models.ForeignKey('django_ledger.LedgerModel', on_delete=models.PROTECT, related_name='transfers')
    source_account = models.ForeignKey('django_ledger.AccountModel', on_delete=models.PROTECT, related_name='outgoing_transfers')
    destination_account = models.ForeignKey('django_ledger.AccountModel', on_delete=models.PROTECT, related_name='incoming_transfers')
    amount = models.DecimalField(max_digits=20, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    transfer_date = models.DateField(default=timezone.localdate)
    description = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    journal_entry = models.OneToOneField('django_ledger.JournalEntryModel', null=True, blank=True, on_delete=models.PROTECT, related_name='source_transfer')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-transfer_date', '-created_at')

    def clean(self):
        super().clean()
        if self.source_account_id and self.destination_account_id and self.source_account_id == self.destination_account_id:
            raise ValidationError({'destination_account': _('Source and destination accounts must be different.')})
        if self.ledger_id and self.entity_id and self.ledger.entity_id != self.entity_id:
            raise ValidationError({'ledger': _('The ledger must belong to the selected entity.')})
        for field_name in ('source_account', 'destination_account'):
            account_id = getattr(self, f'{field_name}_id')
            if account_id and self.entity_id:
                account_entity_id = getattr(getattr(getattr(self, field_name), 'coa_model', None), 'entity_id', None)
                if account_entity_id and account_entity_id != self.entity_id:
                    raise ValidationError({field_name: _('Both accounts must belong to the selected entity.')})
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({'amount': _('Transfer amount must be greater than zero.')})

    @transaction.atomic
    def post(self):
        """Post the transfer as source credit + destination debit; safe to retry."""
        from django_ledger.models import JournalEntryModel, TransactionModel
        self = type(self).objects.select_for_update().get(pk=self.pk)
        if self.status == self.STATUS_POSTED:
            return self.journal_entry
        self.full_clean()
        if not self.ledger.posted or self.ledger.locked:
            raise ValidationError(_('Select a posted, unlocked ledger before posting a transfer.'))
        je = JournalEntryModel.objects.create(
            ledger=self.ledger,
            timestamp=timezone.make_aware(datetime.combine(self.transfer_date, time.min)),
            description=self.description or _('Internal account transfer'),
            origin='account_transfer',
            posted=True,
        )
        TransactionModel.objects.create(journal_entry=je, account=self.source_account, tx_type='credit', amount=self.amount, description=self.description or _('Transfer out'))
        TransactionModel.objects.create(journal_entry=je, account=self.destination_account, tx_type='debit', amount=self.amount, description=self.description or _('Transfer in'))
        self.journal_entry = je
        self.status = self.STATUS_POSTED
        self.save(update_fields=('journal_entry', 'status'))
        return je

    def __str__(self):
        return f'{self.source_account} → {self.destination_account}: {self.amount}'


class RecurringTransactionModel(models.Model):
    """A schedule that creates a balanced journal entry whenever it becomes due."""
    DAILY = 'daily'
    WEEKLY = 'weekly'
    MONTHLY = 'monthly'
    QUARTERLY = 'quarterly'
    YEARLY = 'yearly'
    FREQUENCY_CHOICES = [
        (DAILY, _('Daily')), (WEEKLY, _('Weekly')), (MONTHLY, _('Monthly')),
        (QUARTERLY, _('Quarterly')), (YEARLY, _('Yearly')),
    ]

    entity = models.ForeignKey('django_ledger.EntityModel', on_delete=models.CASCADE, related_name='recurring_transactions')
    ledger = models.ForeignKey('django_ledger.LedgerModel', on_delete=models.PROTECT, related_name='recurring_transactions')
    debit_account = models.ForeignKey('django_ledger.AccountModel', on_delete=models.PROTECT, related_name='recurring_debits')
    credit_account = models.ForeignKey('django_ledger.AccountModel', on_delete=models.PROTECT, related_name='recurring_credits')
    description = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=20, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    frequency = models.CharField(max_length=12, choices=FREQUENCY_CHOICES, default=MONTHLY)
    start_date = models.DateField()
    next_run = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    last_run = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('next_run', 'description')
        indexes = [models.Index(fields=('is_active', 'next_run'), name='djl_recurring_due_idx')]

    def clean(self):
        super().clean()
        if self.debit_account_id and self.credit_account_id and self.debit_account_id == self.credit_account_id:
            raise ValidationError(_('Debit and credit accounts must be different.'))
        if self.ledger_id and self.entity_id and self.ledger.entity_id != self.entity_id:
            raise ValidationError({'ledger': _('The ledger must belong to the selected entity.')})
        for field_name in ('debit_account', 'credit_account'):
            account_id = getattr(self, f'{field_name}_id')
            if account_id and self.entity_id:
                account_entity_id = getattr(getattr(getattr(self, field_name), 'coa_model', None), 'entity_id', None)
                if account_entity_id and account_entity_id != self.entity_id:
                    raise ValidationError({field_name: _('Both accounts must belong to the selected entity.')})
        if self.start_date and self.next_run and self.next_run < self.start_date:
            raise ValidationError({'next_run': _('Next run cannot be before the schedule start date.')})
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': _('End date cannot be before the schedule start date.')})
        if self.end_date and self.next_run and self.next_run > self.end_date:
            raise ValidationError({'next_run': _('Next run cannot be after the schedule end date.')})
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({'amount': _('Recurring amount must be greater than zero.')})

    def _next_date(self, current):
        if self.frequency == self.DAILY:
            return current + timedelta(days=1)
        if self.frequency == self.WEEKLY:
            return current + timedelta(weeks=1)
        months = {self.MONTHLY: 1, self.QUARTERLY: 3, self.YEARLY: 12}[self.frequency]
        month_index = current.month - 1 + months
        year = current.year + month_index // 12
        month = month_index % 12 + 1
        import calendar
        day = min(current.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)

    @transaction.atomic
    def run_once(self, run_date=None):
        """Create one journal entry for the due occurrence and advance the schedule."""
        from django_ledger.models import JournalEntryModel, TransactionModel
        self = type(self).objects.select_for_update().get(pk=self.pk)
        if not self.is_active:
            return None
        if self.end_date and self.next_run > self.end_date:
            self.is_active = False
            self.save(update_fields=('is_active',))
            return None
        self.full_clean()
        run_date = run_date or timezone.localdate()
        if self.next_run > run_date:
            return None
        if not self.ledger.posted or self.ledger.locked:
            raise ValidationError(_('The recurring transaction ledger must be posted and unlocked.'))
        occurrence = self.next_run
        je = JournalEntryModel.objects.create(
            ledger=self.ledger,
            timestamp=timezone.make_aware(datetime.combine(occurrence, time.min)),
            description=self.description,
            origin='recurring_transaction',
            posted=True,
        )
        TransactionModel.objects.create(journal_entry=je, account=self.debit_account, tx_type='debit', amount=self.amount, description=self.description)
        TransactionModel.objects.create(journal_entry=je, account=self.credit_account, tx_type='credit', amount=self.amount, description=self.description)
        self.last_run = occurrence
        self.next_run = self._next_date(occurrence)
        if self.end_date and self.next_run > self.end_date:
            self.is_active = False
        self.save(update_fields=('last_run', 'next_run', 'is_active'))
        return je

    def __str__(self):
        return f'{self.description} ({self.frequency}, next: {self.next_run})'
