from django.db import models
from django.utils.translation import gettext_lazy as _
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from core.models import User


class NotificationTemplate(models.Model):
    class Channel(models.TextChoices):
        IN_APP = 'in_app', _('站内信')
        EMAIL = 'email', _('邮件')
        SMS = 'sms', _('短信')
        WECHAT = 'wechat', _('微信')

    class TriggerType(models.TextChoices):
        BIRTHDAY = 'birthday', _('客户生日')
        CONTRACT_EXPIRY = 'contract_expiry', _('合同到期')
        FOLLOWUP_TASK = 'followup_task', _('回访任务')
        BUDGET_ALERT = 'budget_alert', _('预算预警')
        APPROVAL_REQUEST = 'approval_request', _('审批请求')
        APPROVAL_RESULT = 'approval_result', _('审批结果')
        MEETING_REMINDER = 'meeting_reminder', _('会议提醒')
        ACHIEVEMENT_REVIEW = 'achievement_review', _('成果审核')
        EXPENSE_APPROVAL = 'expense_approval', _('费用审批')
        SYSTEM_ALERT = 'system_alert', _('系统提醒')
        CUSTOM = 'custom', _('自定义')

    name = models.CharField(_('模板名称'), max_length=100)
    code = models.CharField(_('模板代码'), max_length=50, unique=True)
    trigger_type = models.CharField(
        _('触发类型'),
        max_length=30,
        choices=TriggerType.choices,
        default=TriggerType.CUSTOM
    )
    channel = models.CharField(
        _('发送渠道'),
        max_length=20,
        choices=Channel.choices,
        default=Channel.IN_APP
    )
    subject_template = models.CharField(_('主题模板'), max_length=200)
    content_template = models.TextField(_('内容模板'))
    variables = models.JSONField(_('可用变量'), default=list, blank=True)
    is_active = models.BooleanField(_('是否启用'), default=True)
    description = models.TextField(_('描述'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('通知模板')
        verbose_name_plural = _('通知模板管理')
        db_table = 'notification_template'
        ordering = ['code']

    def __str__(self):
        return self.name


class Notification(models.Model):
    class Priority(models.TextChoices):
        HIGH = 'high', _('紧急')
        MEDIUM = 'medium', _('普通')
        LOW = 'low', _('低')

    class Status(models.TextChoices):
        PENDING = 'pending', _('待发送')
        SENDING = 'sending', _('发送中')
        SENT = 'sent', _('已发送')
        FAILED = 'failed', _('发送失败')
        CANCELLED = 'cancelled', _('已取消')

    class Channel(models.TextChoices):
        IN_APP = 'in_app', _('站内信')
        EMAIL = 'email', _('邮件')
        SMS = 'sms', _('短信')
        WECHAT = 'wechat', _('微信')

    template = models.ForeignKey(
        NotificationTemplate,
        on_delete=models.SET_NULL,
        verbose_name=_('模板'),
        related_name='notifications',
        blank=True,
        null=True
    )
    notification_type = models.CharField(_('通知类型'), max_length=50, blank=True, null=True)
    channel = models.CharField(
        _('发送渠道'),
        max_length=20,
        choices=Channel.choices,
        default=Channel.IN_APP
    )
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('接收人'),
        related_name='received_notifications'
    )
    sender = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('发送人'),
        related_name='sent_notifications',
        blank=True,
        null=True
    )
    subject = models.CharField(_('标题'), max_length=200)
    content = models.TextField(_('内容'))
    priority = models.CharField(
        _('优先级'),
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM
    )
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )
    is_read = models.BooleanField(_('是否已读'), default=False)
    read_at = models.DateTimeField(_('读取时间'), blank=True, null=True)
    scheduled_at = models.DateTimeField(_('预定发送时间'), blank=True, null=True)
    sent_at = models.DateTimeField(_('实际发送时间'), blank=True, null=True)
    error_message = models.TextField(_('错误信息'), blank=True, null=True)
    retry_count = models.IntegerField(_('重试次数'), default=0)
    
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        verbose_name=_('关联内容类型'),
        blank=True,
        null=True
    )
    object_id = models.BigIntegerField(_('关联对象ID'), blank=True, null=True)
    related_object = GenericForeignKey('content_type', 'object_id')
    
    action_url = models.URLField(_('操作链接'), blank=True, null=True)
    action_label = models.CharField(_('操作按钮文字'), max_length=50, blank=True, null=True)
    attachments = models.JSONField(_('附件信息'), default=list, blank=True)
    extra_data = models.JSONField(_('扩展数据'), default=dict, blank=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('消息通知')
        verbose_name_plural = _('消息通知管理')
        db_table = 'notification'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', '-created_at']),
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['status', 'scheduled_at']),
        ]

    def __str__(self):
        return f"{self.recipient} - {self.subject}"
    
    def mark_as_read(self):
        if not self.is_read:
            from django.utils import timezone
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at', 'updated_at'])


class TodoTask(models.Model):
    class Priority(models.TextChoices):
        HIGH = 'high', _('紧急')
        MEDIUM = 'medium', _('普通')
        LOW = 'low', _('低')

    class Status(models.TextChoices):
        PENDING = 'pending', _('待处理')
        IN_PROGRESS = 'in_progress', _('处理中')
        COMPLETED = 'completed', _('已完成')
        CANCELLED = 'cancelled', _('已取消')
        EXPIRED = 'expired', _('已过期')

    class TaskType(models.TextChoices):
        FOLLOWUP = 'followup', _('客户跟进')
        VISIT = 'visit', _('上门拜访')
        CALL = 'call', _('电话回访')
        EMAIL = 'email', _('邮件回复')
        APPROVAL = 'approval', _('审批任务')
        MEETING = 'meeting', _('会议准备')
        CONTRACT = 'contract', _('合同处理')
        BUDGET = 'budget', _('预算处理')
        SERVICE = 'service', _('售后服务')
        OTHER = 'other', _('其他')

    title = models.CharField(_('任务标题'), max_length=200)
    task_type = models.CharField(
        _('任务类型'),
        max_length=30,
        choices=TaskType.choices,
        default=TaskType.OTHER
    )
    description = models.TextField(_('任务描述'), blank=True, null=True)
    assignee = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('负责人'),
        related_name='assigned_tasks'
    )
    assigner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('分配人'),
        related_name='assigned_out_tasks',
        blank=True,
        null=True
    )
    priority = models.CharField(
        _('优先级'),
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM
    )
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )
    due_date = models.DateField(_('截止日期'), blank=True, null=True)
    due_time = models.TimeField(_('截止时间'), blank=True, null=True)
    reminder_at = models.DateTimeField(_('提醒时间'), blank=True, null=True)
    reminder_sent = models.BooleanField(_('提醒已发送'), default=False)
    progress = models.IntegerField(_('完成进度(%)'), default=0)
    actual_start_time = models.DateTimeField(_('实际开始时间'), blank=True, null=True)
    actual_end_time = models.DateTimeField(_('实际完成时间'), blank=True, null=True)
    completed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('完成人'),
        related_name='completed_tasks',
        blank=True,
        null=True
    )
    completion_comments = models.TextField(_('完成说明'), blank=True, null=True)
    
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        verbose_name=_('关联内容类型'),
        blank=True,
        null=True
    )
    object_id = models.BigIntegerField(_('关联对象ID'), blank=True, null=True)
    related_object = GenericForeignKey('content_type', 'object_id')
    
    parent_task = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        verbose_name=_('父任务'),
        related_name='sub_tasks',
        blank=True,
        null=True
    )
    tags = models.JSONField(_('标签'), default=list, blank=True)
    attachments = models.JSONField(_('附件'), default=list, blank=True)
    extra_data = models.JSONField(_('扩展数据'), default=dict, blank=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('待办任务')
        verbose_name_plural = _('待办任务管理')
        db_table = 'todo_task'
        ordering = ['-priority', 'due_date', '-created_at']
        indexes = [
            models.Index(fields=['assignee', 'status']),
            models.Index(fields=['due_date']),
            models.Index(fields=['status', 'due_date']),
        ]

    def __str__(self):
        return self.title
    
    def complete(self, user=None, comments=None):
        from django.utils import timezone
        self.status = TodoTask.Status.COMPLETED
        self.progress = 100
        self.actual_end_time = timezone.now()
        self.completed_by = user
        if comments:
            self.completion_comments = comments
        self.save()


class NotificationPreference(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('用户'),
        related_name='notification_preferences'
    )
    email_enabled = models.BooleanField(_('接收邮件通知'), default=True)
    sms_enabled = models.BooleanField(_('接收短信通知'), default=False)
    wechat_enabled = models.BooleanField(_('接收微信通知'), default=False)
    in_app_enabled = models.BooleanField(_('接收站内通知'), default=True)
    
    birthday_reminder = models.BooleanField(_('客户生日提醒'), default=True)
    birthday_reminder_days = models.IntegerField(_('提前提醒天数'), default=3)
    
    contract_expiry_reminder = models.BooleanField(_('合同到期提醒'), default=True)
    contract_expiry_days = models.JSONField(_('到期提醒天数'), default=[7, 3, 1])
    
    followup_reminder = models.BooleanField(_('跟进任务提醒'), default=True)
    followup_reminder_hours = models.IntegerField(_('提前提醒小时'), default=2)
    
    meeting_reminder = models.BooleanField(_('会议提醒'), default=True)
    meeting_reminder_minutes = models.IntegerField(_('提前提醒分钟'), default=30)
    
    approval_reminder = models.BooleanField(_('审批提醒'), default=True)
    
    budget_alert = models.BooleanField(_('预算预警'), default=True)
    budget_alert_threshold = models.DecimalField(
        _('预警阈值(%)'),
        max_digits=5,
        decimal_places=2,
        default=80
    )
    
    quiet_start_time = models.TimeField(_('免打扰开始时间'), default='22:00')
    quiet_end_time = models.TimeField(_('免打扰结束时间'), default='08:00')
    enable_quiet_hours = models.BooleanField(_('启用免打扰'), default=False)
    
    extra_data = models.JSONField(_('扩展配置'), default=dict, blank=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('通知偏好设置')
        verbose_name_plural = _('通知偏好设置')
        db_table = 'notification_preference'

    def __str__(self):
        return f"{self.user} - 通知偏好"


class NotificationLog(models.Model):
    class Status(models.TextChoices):
        SUCCESS = 'success', _('成功')
        FAILED = 'failed', _('失败')
        RETRYING = 'retrying', _('重试中')

    notification = models.ForeignKey(
        Notification,
        on_delete=models.SET_NULL,
        verbose_name=_('通知'),
        related_name='send_logs',
        blank=True,
        null=True
    )
    channel = models.CharField(
        _('发送渠道'),
        max_length=20,
        choices=Notification.Channel.choices
    )
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('接收人'),
        related_name='notification_logs'
    )
    recipient_info = models.CharField(_('接收信息'), max_length=200, blank=True, null=True)
    subject = models.CharField(_('标题'), max_length=200, blank=True, null=True)
    content_preview = models.TextField(_('内容预览'), blank=True, null=True)
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.SUCCESS
    )
    error_message = models.TextField(_('错误信息'), blank=True, null=True)
    retry_count = models.IntegerField(_('重试次数'), default=0)
    external_id = models.CharField(_('外部消息ID'), max_length=100, blank=True, null=True)
    response_data = models.JSONField(_('响应数据'), default=dict, blank=True)
    extra_data = models.JSONField(_('扩展数据'), default=dict, blank=True)
    sent_at = models.DateTimeField(_('发送时间'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('通知发送日志')
        verbose_name_plural = _('通知发送日志')
        db_table = 'notification_log'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', '-created_at']),
            models.Index(fields=['status', 'created_at']),
        ]

    def __str__(self):
        return f"{self.recipient} - {self.get_channel_display()} - {self.get_status_display()}"


class ScheduledNotification(models.Model):
    class Frequency(models.TextChoices):
        ONCE = 'once', _('一次性')
        DAILY = 'daily', _('每天')
        WEEKLY = 'weekly', _('每周')
        MONTHLY = 'monthly', _('每月')
        YEARLY = 'yearly', _('每年')

    template = models.ForeignKey(
        NotificationTemplate,
        on_delete=models.CASCADE,
        verbose_name=_('通知模板'),
        related_name='scheduled_notifications'
    )
    name = models.CharField(_('计划名称'), max_length=100)
    description = models.TextField(_('描述'), blank=True, null=True)
    frequency = models.CharField(
        _('执行频率'),
        max_length=20,
        choices=Frequency.choices,
        default=Frequency.ONCE
    )
    scheduled_at = models.DateTimeField(_('执行时间'))
    next_run_at = models.DateTimeField(_('下次执行时间'), blank=True, null=True)
    last_run_at = models.DateTimeField(_('上次执行时间'), blank=True, null=True)
    run_count = models.IntegerField(_('执行次数'), default=0)
    max_runs = models.IntegerField(_('最大执行次数'), default=1, blank=True, null=True)
    
    recipient_filter = models.JSONField(_('接收人筛选条件'), default=dict, blank=True)
    dynamic_recipients = models.BooleanField(_('动态接收人'), default=True)
    static_recipients = models.ManyToManyField(
        User,
        verbose_name=_('固定接收人'),
        related_name='scheduled_notifications',
        blank=True
    )
    
    context_data = models.JSONField(_('上下文数据'), default=dict, blank=True)
    is_active = models.BooleanField(_('是否启用'), default=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('定时通知计划')
        verbose_name_plural = _('定时通知计划')
        db_table = 'scheduled_notification'
        ordering = ['-created_at']

    def __str__(self):
        return self.name
