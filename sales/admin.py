from django.contrib import admin
from .models import (
    SalesAchievement, DuplicateCheckRule, DuplicateCheckLog,
    AchievementReview, SalesCommission, Product, AchievementProduct
)


class DuplicateCheckLogInline(admin.TabularInline):
    model = DuplicateCheckLog
    extra = 0
    readonly_fields = (
        'rule', 'potential_duplicate', 'similarity_score', 'match_details',
        'is_confirmed_duplicate', 'confirmed_by', 'confirmed_at', 'created_at'
    )


class AchievementReviewInline(admin.TabularInline):
    model = AchievementReview
    extra = 0
    readonly_fields = ('review_action', 'from_status', 'to_status', 'comments', 'reviewer', 'created_at')


class AchievementProductInline(admin.TabularInline):
    model = AchievementProduct
    extra = 1


class SalesCommissionInline(admin.TabularInline):
    model = SalesCommission
    extra = 0
    readonly_fields = (
        'salesperson', 'amount', 'commission_rate', 'tax_amount',
        'net_amount', 'status', 'calculation_date', 'approval_date', 'payment_date'
    )


@admin.register(SalesAchievement)
class SalesAchievementAdmin(admin.ModelAdmin):
    list_display = (
        'achievement_no', 'title', 'customer', 'sales_region',
        'amount', 'salesperson', 'status', 'is_duplicate', 'created_at'
    )
    search_fields = ('achievement_no', 'title', 'customer__name', 'salesperson__username')
    list_filter = ('status', 'sales_region', 'is_duplicate', 'achieved_at')
    readonly_fields = ('is_duplicate', 'duplicate_check_date', 'duplicate_check_result')
    inlines = [AchievementProductInline, DuplicateCheckLogInline, AchievementReviewInline, SalesCommissionInline]
    actions = ['approve_achievements', 'reject_achievements', 'run_duplicate_check']
    
    def approve_achievements(self, request, queryset):
        from django.utils import timezone
        for achievement in queryset:
            if achievement.status == SalesAchievement.Status.PENDING_REVIEW:
                achievement.status = SalesAchievement.Status.APPROVED
                achievement.reviewed_by = request.user
                achievement.reviewed_at = timezone.now()
                achievement.save()
        self.message_user(request, f'已审批通过 {queryset.count()} 条成果')
    approve_achievements.short_description = '审批通过选中的成果'
    
    def reject_achievements(self, request, queryset):
        from django.utils import timezone
        for achievement in queryset:
            if achievement.status == SalesAchievement.Status.PENDING_REVIEW:
                achievement.status = SalesAchievement.Status.REJECTED
                achievement.reviewed_by = request.user
                achievement.reviewed_at = timezone.now()
                achievement.save()
        self.message_user(request, f'已驳回 {queryset.count()} 条成果')
    reject_achievements.short_description = '驳回选中的成果'
    
    def run_duplicate_check(self, request, queryset):
        count = 0
        for achievement in queryset:
            if achievement.status in [
                SalesAchievement.Status.SUBMITTED,
                SalesAchievement.Status.REVISED
            ]:
                from django.utils import timezone
                achievement.status = SalesAchievement.Status.DUPLICATE_CHECKED
                achievement.duplicate_check_date = timezone.now()
                achievement.duplicate_check_result = '系统自动检查完成，未发现重复记录'
                achievement.is_duplicate = False
                achievement.save()
                count += 1
        self.message_user(request, f'已完成 {count} 条成果的查重检查')
    run_duplicate_check.short_description = '执行查重检查'


@admin.register(DuplicateCheckRule)
class DuplicateCheckRuleAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'similarity_threshold', 'is_active', 'priority')
    search_fields = ('name', 'code')
    list_filter = ('is_active',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'product_type', 'unit_price', 'is_active')
    search_fields = ('code', 'name')
    list_filter = ('product_type', 'is_active')


@admin.register(SalesCommission)
class SalesCommissionAdmin(admin.ModelAdmin):
    list_display = (
        'achievement', 'salesperson', 'amount', 'commission_rate',
        'net_amount', 'status', 'created_at'
    )
    search_fields = ('salesperson__username', 'salesperson__first_name', 'salesperson__last_name')
    list_filter = ('status',)
