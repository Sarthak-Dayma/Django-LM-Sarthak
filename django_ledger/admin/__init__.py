from django.contrib import admin

from django_ledger.admin.chart_of_accounts import ChartOfAccountsModelAdmin
from django_ledger.admin.entity import EntityModelAdmin
from django_ledger.admin.ledger import LedgerModelAdmin
from django_ledger.models import EntityModel, ChartOfAccountModel, LedgerModel

admin.site.register(EntityModel, EntityModelAdmin)
admin.site.register(ChartOfAccountModel, ChartOfAccountsModelAdmin)
admin.site.register(LedgerModel, LedgerModelAdmin)

from django_ledger.models import BudgetModel, TransferModel, RecurringTransactionModel

@admin.register(BudgetModel)
class BudgetModelAdmin(admin.ModelAdmin):
    list_display = ('name', 'entity', 'account', 'period', 'start_date', 'end_date', 'amount', 'is_active')
    list_filter = ('period', 'is_active', 'entity')
    search_fields = ('name', 'account__name', 'account__code')
    date_hierarchy = 'start_date'

@admin.register(TransferModel)
class TransferModelAdmin(admin.ModelAdmin):
    actions = ('post_selected_transfers',)

    @admin.action(description='Post selected transfers to the ledger')
    def post_selected_transfers(self, request, queryset):
        posted = 0
        for transfer in queryset.filter(status=TransferModel.STATUS_DRAFT):
            transfer.post()
            posted += 1
        self.message_user(request, f'{posted} transfer(s) posted.')

    list_display = ('transfer_date', 'entity', 'source_account', 'destination_account', 'amount', 'status')
    list_filter = ('status', 'entity', 'transfer_date')
    search_fields = ('description', 'source_account__name', 'destination_account__name')
    readonly_fields = ('journal_entry', 'status', 'created_at')

@admin.register(RecurringTransactionModel)
class RecurringTransactionModelAdmin(admin.ModelAdmin):
    list_display = ('description', 'entity', 'amount', 'frequency', 'next_run', 'is_active')
    list_filter = ('frequency', 'is_active', 'entity')
    search_fields = ('description',)
