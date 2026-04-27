from django.contrib import admin
from .models import (
    ExpenseCategory, BudgetPeriod, Budget, BudgetAdjustment,
    ExpenseClaim, ExpenseItem, BudgetFreezeLog
)


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'parent', 'is_active')
    search_fields = ('name', 'code')
    list_filter = ('is_active',)


@admin.register(BudgetPeriod)
class BudgetPeriodAdmin(admin.ModelAdmin):
    list_display = ('name', 'period_type', 'start_date', 'end_date', 'is_active')
    search_fields = ('name',)
    list_filter = ('period_type', 'is_active')


class BudgetAdjustmentInline(admin.TabularInline):
    model = BudgetAdjustment
    extra = 0
    readonly_fields = ('adjustment_type', 'amount', 'before_amount', 'after_amount', 'reason', 'created_by', 'created_at')


class BudgetFreezeLogInline(admin.TabularInline):
    model = BudgetFreezeLog
    extra = 0
    readonly_fields = ('action', 'amount', 'before_frozen', 'after_frozen', 'before_used', 'after_used', 'reason', 'operator', 'created_at')


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'sales_region', 'period', 'category',
        'total_amount', 'used_amount', 'frozen_amount', 'remaining_amount',
        'status'
    )
    search_fields = ('name', 'sales_region__name', 'period__name')
    list_filter = ('status', 'sales_region', 'period', 'category')
    readonly_fields = ('used_amount', 'frozen_amount', 'remaining_amount')
    inlines = [BudgetAdjustmentInline, BudgetFreezeLogInline]
    
    def remaining_amount(self, obj):
        return obj.remaining_amount
    remaining_amount.short_description = '剩余金额'


class ExpenseItemInline(admin.TabularInline):
    model = ExpenseItem
    extra = 1


@admin.register(ExpenseClaim)
class ExpenseClaimAdmin(admin.ModelAdmin):
    list_display = (
        'claim_no', 'title', 'applicant', 'sales_region', 'budget',
        'total_amount', 'status', 'created_at'
    )
    search_fields = ('claim_no', 'title', 'applicant__username', 'applicant__first_name', 'applicant__last_name')
    list_filter = ('status', 'sales_region', 'category', 'expense_date')
    readonly_fields = ('budget_check_passed', 'budget_check_message')
    inlines = [ExpenseItemInline]
    actions = ['approve_claims', 'reject_claims']
    
    def approve_claims(self, request, queryset):
        from django.utils import timezone
        for claim in queryset:
            if claim.status == ExpenseClaim.Status.PENDING_APPROVAL:
                claim.status = ExpenseClaim.Status.APPROVED
                claim.approved_by = request.user
                claim.approved_at = timezone.now()
                claim.save()
        self.message_user(request, f'已审批通过 {queryset.count()} 条报销单')
    approve_claims.short_description = '审批通过选中的报销单'
    
    def reject_claims(self, request, queryset):
        from django.utils import timezone
        for claim in queryset:
            if claim.status == ExpenseClaim.Status.PENDING_APPROVAL:
                claim.status = ExpenseClaim.Status.REJECTED
                claim.approved_by = request.user
                claim.approved_at = timezone.now()
                claim.save()
        self.message_user(request, f'已驳回 {queryset.count()} 条报销单')
    reject_claims.short_description = '驳回选中的报销单'
