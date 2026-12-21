# Generated for the Django Ledger Lite budgeting and scheduling extensions.
import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('django_ledger', '0030_alter_accountmodel_role')]

    operations = [
        migrations.CreateModel(
            name='BudgetModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=120)),
                ('period', models.CharField(choices=[('monthly', 'Monthly'), ('quarterly', 'Quarterly'), ('annual', 'Annual'), ('custom', 'Custom')], default='monthly', max_length=12)),
                ('start_date', models.DateField()),
                ('end_date', models.DateField()),
                ('amount', models.DecimalField(decimal_places=2, max_digits=20, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('notes', models.TextField(blank=True)),
                ('is_active', models.BooleanField(default=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('account', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='budgets', to='django_ledger.accountmodel')),
                ('entity', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='budgets', to='django_ledger.entitymodel')),
            ],
            options={'ordering': ('-start_date', 'name'), 'indexes': [models.Index(fields=['entity', 'start_date', 'end_date'], name='djl_budget_entity_dates')]},
        ),
        migrations.CreateModel(
            name='TransferModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('amount', models.DecimalField(decimal_places=2, max_digits=20, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('transfer_date', models.DateField(default=django.utils.timezone.localdate)),
                ('description', models.CharField(blank=True, max_length=120)),
                ('status', models.CharField(choices=[('draft', 'Draft'), ('posted', 'Posted')], default='draft', max_length=10)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('destination_account', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='incoming_transfers', to='django_ledger.accountmodel')),
                ('entity', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='transfers', to='django_ledger.entitymodel')),
                ('journal_entry', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='source_transfer', to='django_ledger.journalentrymodel')),
                ('ledger', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='transfers', to='django_ledger.ledgermodel')),
                ('source_account', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='outgoing_transfers', to='django_ledger.accountmodel')),
            ],
            options={'ordering': ('-transfer_date', '-created_at')},
        ),
        migrations.CreateModel(
            name='RecurringTransactionModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(max_length=120)),
                ('amount', models.DecimalField(decimal_places=2, max_digits=20, validators=[django.core.validators.MinValueValidator(Decimal('0.01'))])),
                ('frequency', models.CharField(choices=[('daily', 'Daily'), ('weekly', 'Weekly'), ('monthly', 'Monthly'), ('quarterly', 'Quarterly'), ('yearly', 'Yearly')], default='monthly', max_length=12)),
                ('start_date', models.DateField()),
                ('next_run', models.DateField()),
                ('end_date', models.DateField(blank=True, null=True)),
                ('is_active', models.BooleanField(default=True)),
                ('last_run', models.DateField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('credit_account', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='recurring_credits', to='django_ledger.accountmodel')),
                ('debit_account', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='recurring_debits', to='django_ledger.accountmodel')),
                ('entity', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='recurring_transactions', to='django_ledger.entitymodel')),
                ('ledger', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='recurring_transactions', to='django_ledger.ledgermodel')),
            ],
            options={'ordering': ('next_run', 'description'), 'indexes': [models.Index(fields=['is_active', 'next_run'], name='djl_recurring_due_idx')]},
        ),
    ]
