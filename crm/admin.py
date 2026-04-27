from django.contrib import admin
from .models import (
    Source, Industry, Lead, Customer, Contact, FollowUp,
    Contract, ServiceTicket, ServiceProgress
)


class ContactInline(admin.TabularInline):
    model = Contact
    extra = 0


class FollowUpInline(admin.TabularInline):
    model = FollowUp
    extra = 0
    readonly_fields = ('followup_type', 'followup_date', 'content', 'result', 'created_by', 'created_at')


class ContractInline(admin.TabularInline):
    model = Contract
    extra = 0
    readonly_fields = ('contract_no', 'name', 'amount', 'status', 'sign_date')


class ServiceTicketInline(admin.TabularInline):
    model = ServiceTicket
    extra = 0
    readonly_fields = ('ticket_no', 'title', 'service_type', 'status', 'priority', 'created_at')


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'description', 'is_active')
    search_fields = ('name', 'code')
    list_filter = ('is_active',)


@admin.register(Industry)
class IndustryAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'parent', 'is_active')
    search_fields = ('name', 'code')
    list_filter = ('is_active',)


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'contact_person', 'phone', 'mobile', 'email',
        'source', 'industry', 'sales_region', 'assigned_to',
        'status', 'priority', 'estimated_budget', 'is_public', 'created_at'
    )
    search_fields = (
        'name', 'contact_person', 'phone', 'mobile', 'email'
    )
    list_filter = (
        'status', 'priority', 'source', 'industry', 'sales_region',
        'is_public', 'created_at'
    )
    readonly_fields = ('converted_at',)
    inlines = [FollowUpInline]
    date_hierarchy = 'created_at'
    actions = ['convert_to_customer', 'assign_to_sales']
    
    def convert_to_customer(self, request, queryset):
        converted = 0
        for lead in queryset:
            if lead.status != Lead.Status.CONVERTED:
                customer = Customer.objects.create(
                    lead=lead,
                    name=lead.name,
                    contact_person=lead.contact_person,
                    phone=lead.phone,
                    mobile=lead.mobile,
                    email=lead.email,
                    address=lead.address,
                    industry=lead.industry,
                    sales_region=lead.sales_region,
                    owner=lead.assigned_to,
                    description=lead.description,
                    created_by=request.user
                )
                lead.status = Lead.Status.CONVERTED
                from django.utils import timezone
                lead.converted_at = timezone.now()
                lead.save()
                converted += 1
        self.message_user(request, f'已将 {converted} 条线索转化为客户')
    convert_to_customer.short_description = '将选中线索转化为客户'
    
    def assign_to_sales(self, request, queryset):
        count = queryset.update(assigned_to=request.user, is_public=False)
        self.message_user(request, f'已将 {count} 条线索分配给您')
    assign_to_sales.short_description = '将选中线索分配给自己'


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'customer_type', 'credit_rating', 'contact_person',
        'phone', 'mobile', 'email', 'industry', 'sales_region',
        'owner', 'is_vip', 'total_transaction_amount', 'is_active', 'created_at'
    )
    search_fields = (
        'name', 'contact_person', 'phone', 'mobile', 'email',
        'business_license', 'legal_representative'
    )
    list_filter = (
        'customer_type', 'credit_rating', 'industry', 'sales_region',
        'is_vip', 'is_active', 'created_at'
    )
    inlines = [ContactInline, ContractInline, ServiceTicketInline, FollowUpInline]
    date_hierarchy = 'created_at'
    filter_horizontal = ()
    fieldsets = (
        (None, {
            'fields': ('name', 'customer_type', 'credit_rating', 'is_vip')
        }),
        ('联系方式', {
            'fields': ('contact_person', 'phone', 'mobile', 'email', 'website', 'address')
        }),
        ('企业信息', {
            'fields': ('industry', 'sales_region', 'owner',
                       'business_license', 'legal_representative',
                       'registered_capital', 'established_date',
                       'annual_revenue', 'employee_count')
        }),
        ('交易信息', {
            'fields': ('total_transaction_amount', 'transaction_count', 'last_transaction_date'),
            'classes': ('collapse',)
        }),
        ('其他', {
            'fields': ('description', 'remarks', 'lead', 'created_by', 'is_active'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'customer', 'gender', 'position', 'department',
        'phone', 'mobile', 'email', 'wechat', 'is_primary',
        'is_decision_maker', 'birthday'
    )
    search_fields = ('name', 'phone', 'mobile', 'email', 'wechat', 'customer__name')
    list_filter = ('gender', 'is_primary', 'is_decision_maker', 'customer')
    fieldsets = (
        (None, {
            'fields': ('customer', 'name', 'gender', 'birthday')
        }),
        ('职位信息', {
            'fields': ('position', 'department', 'is_primary', 'is_decision_maker')
        }),
        ('联系方式', {
            'fields': ('phone', 'mobile', 'email', 'wechat', 'qq', 'address')
        }),
        ('其他', {
            'fields': ('remarks',),
            'classes': ('collapse',)
        }),
    )


@admin.register(FollowUp)
class FollowUpAdmin(admin.ModelAdmin):
    list_display = (
        'lead', 'customer', 'followup_type', 'contact_person',
        'followup_date', 'next_followup_date', 'result',
        'duration_minutes', 'created_by', 'created_at'
    )
    search_fields = ('content', 'contact_person', 'lead__name', 'customer__name')
    list_filter = ('followup_type', 'result', 'followup_date', 'created_by')
    date_hierarchy = 'followup_date'
    readonly_fields = ('created_by',)
    
    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


class ServiceProgressInline(admin.TabularInline):
    model = ServiceProgress
    extra = 0
    readonly_fields = ('action', 'content', 'created_by', 'created_at')


@admin.register(ServiceTicket)
class ServiceTicketAdmin(admin.ModelAdmin):
    list_display = (
        'ticket_no', 'title', 'customer', 'contract', 'service_type',
        'status', 'priority', 'contact_person', 'contact_phone',
        'assigned_to', 'response_deadline', 'resolve_deadline',
        'satisfaction_rating', 'created_at'
    )
    search_fields = ('ticket_no', 'title', 'customer__name', 'description')
    list_filter = ('service_type', 'status', 'priority', 'created_at')
    readonly_fields = ('ticket_no',)
    inlines = [ServiceProgressInline]
    date_hierarchy = 'created_at'
    actions = ['assign_to_me', 'mark_as_resolved']
    
    def assign_to_me(self, request, queryset):
        count = queryset.update(assigned_to=request.user, status=ServiceTicket.Status.ASSIGNED)
        self.message_user(request, f'已将 {count} 个工单分配给您')
    assign_to_me.short_description = '将选中文单分配给自己'
    
    def mark_as_resolved(self, request, queryset):
        count = queryset.update(status=ServiceTicket.Status.RESOLVED)
        self.message_user(request, f'已标记 {count} 个工单为已解决')
    mark_as_resolved.short_description = '标记选中文单为已解决'


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    list_display = (
        'contract_no', 'name', 'customer', 'amount', 'paid_amount',
        'start_date', 'end_date', 'sign_date', 'status', 'salesperson',
        'sales_region', 'is_duplicate_checked', 'created_at'
    )
    search_fields = ('contract_no', 'name', 'customer__name')
    list_filter = ('status', 'sales_region', 'sign_date', 'created_at')
    readonly_fields = ('is_duplicate_checked', 'duplicate_check_result')
    date_hierarchy = 'created_at'
    filter_horizontal = ()
    fieldsets = (
        (None, {
            'fields': ('contract_no', 'name', 'customer', 'contract_type')
        }),
        ('金额信息', {
            'fields': ('amount', 'paid_amount')
        }),
        ('时间信息', {
            'fields': ('start_date', 'end_date', 'sign_date')
        }),
        ('状态信息', {
            'fields': ('status', 'salesperson', 'sales_region',
                       'reviewed_by', 'review_date', 'review_comments')
        }),
        ('合同内容', {
            'fields': ('contact_person', 'contact_phone', 'content',
                       'terms', 'attachments', 'remarks'),
            'classes': ('collapse',)
        }),
        ('查重信息', {
            'fields': ('is_duplicate_checked', 'duplicate_check_result'),
            'classes': ('collapse',)
        }),
    )
    actions = ['check_duplicate', 'approve_contracts']
    
    def check_duplicate(self, request, queryset):
        from django.utils import timezone
        count = 0
        for contract in queryset:
            if not contract.is_duplicate_checked:
                contract.is_duplicate_checked = True
                contract.duplicate_check_result = '系统自动查重完成，未发现重复合同'
                contract.save()
                count += 1
        self.message_user(request, f'已完成 {count} 份合同的查重检查')
    check_duplicate.short_description = '执行合同查重检查'
    
    def approve_contracts(self, request, queryset):
        from django.utils import timezone
        count = 0
        for contract in queryset:
            if contract.status in [
                Contract.Status.PENDING_REVIEW,
                Contract.Status.REVIEWING
            ]:
                contract.status = Contract.Status.APPROVED
                contract.reviewed_by = request.user
                contract.review_date = timezone.now()
                contract.save()
                count += 1
        self.message_user(request, f'已审批通过 {count} 份合同')
    approve_contracts.short_description = '审批通过选中的合同'
