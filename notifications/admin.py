from django.contrib import admin
from .models import (
    NotificationTemplate, Notification, TodoTask,
    NotificationPreference, NotificationLog, ScheduledNotification
)


@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'trigger_type', 'channel', 'is_active')
    search_fields = ('name', 'code')
    list_filter = ('trigger_type', 'channel', 'is_active')
    fieldsets = (
        (None, {
            'fields': ('name', 'code', 'trigger_type', 'channel', 'is_active')
        }),
        ('模板内容', {
            'fields': ('subject_template', 'content_template', 'variables')
        }),
        ('其他', {
            'fields': ('description',),
            'classes': ('collapse',)
        }),
    )


class NotificationLogInline(admin.TabularInline):
    model = NotificationLog
    extra = 0
    readonly_fields = ('channel', 'recipient', 'status', 'error_message', 'sent_at', 'created_at')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        'recipient', 'channel', 'subject', 'priority',
        'status', 'is_read', 'created_at'
    )
    search_fields = ('subject', 'content', 'recipient__username', 'recipient__first_name', 'recipient__last_name')
    list_filter = ('channel', 'priority', 'status', 'is_read', 'created_at')
    readonly_fields = ('is_read', 'read_at', 'sent_at', 'error_message')
    inlines = [NotificationLogInline]
    actions = ['mark_as_read', 'mark_as_unread', 'send_now']
    
    def mark_as_read(self, request, queryset):
        from django.utils import timezone
        count = queryset.filter(is_read=False).update(is_read=True, read_at=timezone.now())
        self.message_user(request, f'已标记 {count} 条消息为已读')
    mark_as_read.short_description = '标记选中消息为已读'
    
    def mark_as_unread(self, request, queryset):
        count = queryset.filter(is_read=True).update(is_read=False, read_at=None)
        self.message_user(request, f'已标记 {count} 条消息为未读')
    mark_as_unread.short_description = '标记选中消息为未读'
    
    def send_now(self, request, queryset):
        count = 0
        for notification in queryset:
            if notification.status == Notification.Status.PENDING:
                notification.status = Notification.Status.SENT
                count += 1
                notification.save()
        self.message_user(request, f'已发送 {count} 条消息')
    send_now.short_description = '立即发送选中消息'


@admin.register(TodoTask)
class TodoTaskAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'task_type', 'assignee', 'priority',
        'status', 'due_date', 'progress', 'created_at'
    )
    search_fields = ('title', 'description', 'assignee__username', 'assignee__first_name', 'assignee__last_name')
    list_filter = ('task_type', 'priority', 'status', 'due_date')
    filter_horizontal = ()
    fieldsets = (
        (None, {
            'fields': ('title', 'task_type', 'description')
        }),
        ('分配信息', {
            'fields': ('assignee', 'assigner', 'priority')
        }),
        ('时间信息', {
            'fields': ('due_date', 'due_time', 'reminder_at', 'reminder_sent')
        }),
        ('进度信息', {
            'fields': ('status', 'progress', 'actual_start_time', 'actual_end_time', 'completed_by', 'completion_comments')
        }),
        ('其他', {
            'fields': ('parent_task', 'tags', 'attachments', 'extra_data', 'remarks'),
            'classes': ('collapse',)
        }),
    )
    actions = ['mark_as_completed', 'mark_as_pending']
    
    def mark_as_completed(self, request, queryset):
        from django.utils import timezone
        for task in queryset:
            if task.status != TodoTask.Status.COMPLETED:
                task.status = TodoTask.Status.COMPLETED
                task.progress = 100
                task.actual_end_time = timezone.now()
                task.completed_by = request.user
                task.save()
        self.message_user(request, f'已完成 {queryset.count()} 条任务')
    mark_as_completed.short_description = '标记选中任务为已完成'
    
    def mark_as_pending(self, request, queryset):
        count = queryset.exclude(status=TodoTask.Status.CANCELLED).update(
            status=TodoTask.Status.PENDING
        )
        self.message_user(request, f'已重置 {count} 条任务为待处理')
    mark_as_pending.short_description = '重置选中任务为待处理'


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = (
        'user', 'email_enabled', 'sms_enabled', 'wechat_enabled',
        'in_app_enabled', 'enable_quiet_hours', 'updated_at'
    )
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    readonly_fields = ('user',)
    fieldsets = (
        (None, {
            'fields': ('user',)
        }),
        ('渠道开关', {
            'fields': ('email_enabled', 'sms_enabled', 'wechat_enabled', 'in_app_enabled')
        }),
        ('提醒设置', {
            'fields': (
                'birthday_reminder', 'birthday_reminder_days',
                'contract_expiry_reminder', 'contract_expiry_days',
                'followup_reminder', 'followup_reminder_hours',
                'meeting_reminder', 'meeting_reminder_minutes',
                'approval_reminder', 'budget_alert', 'budget_alert_threshold'
            )
        }),
        ('免打扰', {
            'fields': ('enable_quiet_hours', 'quiet_start_time', 'quiet_end_time')
        }),
    )


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = (
        'recipient', 'channel', 'status', 'sent_at', 'created_at'
    )
    search_fields = ('recipient__username', 'subject', 'external_id')
    list_filter = ('channel', 'status', 'created_at')
    readonly_fields = (
        'notification', 'channel', 'recipient', 'recipient_info',
        'subject', 'content_preview', 'status', 'error_message',
        'retry_count', 'external_id', 'response_data', 'sent_at'
    )


@admin.register(ScheduledNotification)
class ScheduledNotificationAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'template', 'frequency', 'scheduled_at',
        'next_run_at', 'last_run_at', 'run_count', 'is_active'
    )
    search_fields = ('name', 'template__name')
    list_filter = ('frequency', 'is_active')
    filter_horizontal = ('static_recipients',)
    actions = ['activate_schedules', 'deactivate_schedules']
    
    def activate_schedules(self, request, queryset):
        count = queryset.update(is_active=True)
        self.message_user(request, f'已激活 {count} 条定时计划')
    activate_schedules.short_description = '激活选中的定时计划'
    
    def deactivate_schedules(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f'已停用 {count} 条定时计划')
    deactivate_schedules.short_description = '停用选中的定时计划'
