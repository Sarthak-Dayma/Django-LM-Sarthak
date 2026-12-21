# Django Ledger Lite

A deliberately reduced web application based on [django-ledger](https://github.com/arrobalytics/django-ledger), a double-entry accounting system by Miguel Sanda / EDMA Group. This repository retains the upstream accounting engine and schema where those pieces are dependencies of the retained workflows, while reducing the exposed product surface. It is licensed under GPL-3.0-or-later; see `LICENSE`.

## Core functionality

- User login and company/entity management, including departments (units)
- Chart of accounts, account management and ledgers
- Journal entries and double-entry transactions
- Customer and vendor management
- Invoices and bills
- Products, services, expense items and units of measure
- Balance sheet, income statement and cash flow statement

## Added functionality

The Lite extension adds three practical personal/business finance workflows. They are available through Django Admin (`/admin/`) after migrations and a superuser have been created.

### Budgets

- Create a budget for an entity and account with a date range and monthly, quarterly, annual or custom label.
- Calculate actual net debit activity from posted journal entries in the budget date range.
- Expose remaining budget and utilization percentage as model properties.
- Budgets are planning records; they do not post accounting entries themselves.

### Account transfers

- Create a draft transfer between two distinct accounts belonging to the same entity.
- Post a transfer using the **Post selected transfers to the ledger** admin action.
- Posting creates a balanced journal entry (credit source account, debit destination account) in the selected posted, unlocked ledger.
- Posting is atomic and safe to retry after a successful post.

### Recurring transactions

- Schedule balanced debit/credit journal entries daily, weekly, monthly, quarterly or yearly.
- Set start date, next run date, optional end date and active state.
- Run due schedules with the management command below. Missed occurrences are caught up one occurrence at a time, producing a separate journal entry for each scheduled date.

```bash
python manage.py run_recurring_transactions
# or run schedules due through a chosen date
python manage.py run_recurring_transactions --date 2026-12-31
```

Schedule this command with cron, systemd timers or your deployment scheduler. The command is not run automatically by the web server.

## Deliberately excluded from the Lite web app

Purchase orders, estimates, contracts, inventory workflows, bank account workflows, OFX/QFX bank statement import, receipts, closing-entry UI and the feedback form are not part of the intended Lite user experience. Related upstream models and migrations remain in the package for compatibility with the accounting engine; their presence in the Python package does not mean that a complete user workflow is exposed.

## Run locally

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
export SECRET_KEY='replace-with-a-long-random-secret'  # PowerShell: $env:SECRET_KEY='...'
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/admin/` to manage budgets, transfers and recurring transaction schedules. A transfer requires a posted and unlocked ledger. Recurring transaction schedules also require a posted and unlocked ledger and accounts that can accept transactions.

## Important accounting notes

- Transfer and recurring transaction posting uses the existing journal-entry and transaction models; it does not write directly to account balances.
- A transfer is represented as a credit to the source account and a debit to the destination account.
- A recurring transaction is represented as one debit and one equal credit.
- Budget actuals include posted journal entries only. The calculation is net debit activity on the selected account; choose expense accounts for conventional expense-budget reporting.
- Configure backups, access controls and a reliable scheduler before using this for real financial records. This is software, not accounting, tax or legal advice.

## License and attribution

Django Ledger Lite is a derivative of Django Ledger. Preserve the upstream GPL-3.0-or-later license and attribution notices when redistributing modified versions.
