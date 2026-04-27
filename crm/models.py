from django.db import models
from django.utils.translation import gettext_lazy as _
from core.models import User, SalesRegion


class Source(models.Model):
    name = models.CharField(_('来源名称'), max_length=50)
    code = models.CharField(_('来源代码'), max_length=20, unique=True)
    description = models.TextField(_('描述'), blank=True, null=True)
    is_active = models.BooleanField(_('是否启用'), default=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('客户来源')
        verbose_name_plural = _('客户来源管理')
        db_table = 'crm_source'
        ordering = ['code']

    def __str__(self):
        return self.name


class Industry(models.Model):
    name = models.CharField(_('行业名称'), max_length=50)
    code = models.CharField(_('行业代码'), max_length=20, unique=True)
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        verbose_name=_('父级行业'),
        related_name='children',
        blank=True,
        null=True
    )
    is_active = models.BooleanField(_('是否启用'), default=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('行业分类')
        verbose_name_plural = _('行业分类管理')
        db_table = 'crm_industry'
        ordering = ['code']

    def __str__(self):
        return self.name


class Lead(models.Model):
    class Status(models.TextChoices):
        NEW = 'new', _('新线索')
        CONTACTED = 'contacted', _('已联系')
        FOLLOWING = 'following', _('跟进中')
        QUALIFIED = 'qualified', _('已确认')
        CONVERTED = 'converted', _('已转化')
        LOST = 'lost', _('已流失')
    
    class Priority(models.TextChoices):
        HIGH = 'high', _('高')
        MEDIUM = 'medium', _('中')
        LOW = 'low', _('低')

    name = models.CharField(_('客户名称'), max_length=200)
    contact_person = models.CharField(_('联系人'), max_length=100, blank=True, null=True)
    phone = models.CharField(_('联系电话'), max_length=50, blank=True, null=True)
    mobile = models.CharField(_('手机号'), max_length=20, blank=True, null=True)
    email = models.EmailField(_('邮箱'), blank=True, null=True)
    address = models.TextField(_('地址'), blank=True, null=True)
    source = models.ForeignKey(
        Source,
        on_delete=models.SET_NULL,
        verbose_name=_('客户来源'),
        related_name='leads',
        blank=True,
        null=True
    )
    industry = models.ForeignKey(
        Industry,
        on_delete=models.SET_NULL,
        verbose_name=_('所属行业'),
        related_name='leads',
        blank=True,
        null=True
    )
    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.SET_NULL,
        verbose_name=_('销售区域'),
        related_name='leads',
        blank=True,
        null=True
    )
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('分配给'),
        related_name='assigned_leads',
        blank=True,
        null=True
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('创建人'),
        related_name='created_leads',
        blank=True,
        null=True
    )
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.NEW
    )
    priority = models.CharField(
        _('优先级'),
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM
    )
    estimated_budget = models.DecimalField(
        _('预估预算'),
        max_digits=15,
        decimal_places=2,
        default=0,
        blank=True,
        null=True
    )
    next_followup_date = models.DateField(_('下次跟进日期'), blank=True, null=True)
    description = models.TextField(_('需求描述'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    is_public = models.BooleanField(_('是否公海线索'), default=False)
    converted_at = models.DateTimeField(_('转化时间'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('销售线索')
        verbose_name_plural = _('销售线索管理')
        db_table = 'crm_lead'
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class Customer(models.Model):
    class CustomerType(models.TextChoices):
        ENTERPRISE = 'enterprise', _('企业客户')
        INDIVIDUAL = 'individual', _('个人客户')
    
    class CreditRating(models.TextChoices):
        AAA = 'aaa', _('AAA')
        AA = 'aa', _('AA')
        A = 'a', _('A')
        BBB = 'bbb', _('BBB')
        BB = 'bb', _('BB')
        B = 'b', _('B')

    lead = models.OneToOneField(
        Lead,
        on_delete=models.SET_NULL,
        verbose_name=_('对应线索'),
        related_name='customer',
        blank=True,
        null=True
    )
    name = models.CharField(_('客户名称'), max_length=200)
    customer_type = models.CharField(
        _('客户类型'),
        max_length=20,
        choices=CustomerType.choices,
        default=CustomerType.ENTERPRISE
    )
    credit_rating = models.CharField(
        _('信用等级'),
        max_length=10,
        choices=CreditRating.choices,
        blank=True,
        null=True
    )
    contact_person = models.CharField(_('主联系人'), max_length=100, blank=True, null=True)
    phone = models.CharField(_('联系电话'), max_length=50, blank=True, null=True)
    mobile = models.CharField(_('手机号'), max_length=20, blank=True, null=True)
    email = models.EmailField(_('邮箱'), blank=True, null=True)
    website = models.URLField(_('网站'), blank=True, null=True)
    address = models.TextField(_('地址'), blank=True, null=True)
    industry = models.ForeignKey(
        Industry,
        on_delete=models.SET_NULL,
        verbose_name=_('所属行业'),
        related_name='customers',
        blank=True,
        null=True
    )
    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.SET_NULL,
        verbose_name=_('销售区域'),
        related_name='customers',
        blank=True,
        null=True
    )
    owner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('客户负责人'),
        related_name='owned_customers',
        blank=True,
        null=True
    )
    business_license = models.CharField(_('营业执照号'), max_length=100, blank=True, null=True)
    legal_representative = models.CharField(_('法人代表'), max_length=100, blank=True, null=True)
    registered_capital = models.DecimalField(
        _('注册资本'),
        max_digits=15,
        decimal_places=2,
        blank=True,
        null=True
    )
    established_date = models.DateField(_('成立日期'), blank=True, null=True)
    annual_revenue = models.DecimalField(
        _('年营收'),
        max_digits=15,
        decimal_places=2,
        blank=True,
        null=True
    )
    employee_count = models.IntegerField(_('员工人数'), blank=True, null=True)
    description = models.TextField(_('客户简介'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    is_vip = models.BooleanField(_('是否VIP客户'), default=False)
    total_transaction_amount = models.DecimalField(
        _('累计交易金额'),
        max_digits=15,
        decimal_places=2,
        default=0
    )
    transaction_count = models.IntegerField(_('交易次数'), default=0)
    last_transaction_date = models.DateField(_('最后交易日期'), blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('创建人'),
        related_name='created_customers',
        blank=True,
        null=True
    )
    is_active = models.BooleanField(_('是否活跃'), default=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('客户档案')
        verbose_name_plural = _('客户档案管理')
        db_table = 'crm_customer'
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class Contact(models.Model):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        verbose_name=_('所属客户'),
        related_name='contacts'
    )
    name = models.CharField(_('姓名'), max_length=100)
    gender = models.CharField(
        _('性别'),
        max_length=10,
        choices=[('male', _('男')), ('female', _('女'))],
        blank=True,
        null=True
    )
    position = models.CharField(_('职位'), max_length=100, blank=True, null=True)
    department = models.CharField(_('部门'), max_length=100, blank=True, null=True)
    phone = models.CharField(_('办公电话'), max_length=50, blank=True, null=True)
    mobile = models.CharField(_('手机号'), max_length=20, blank=True, null=True)
    email = models.EmailField(_('邮箱'), blank=True, null=True)
    wechat = models.CharField(_('微信'), max_length=50, blank=True, null=True)
    qq = models.CharField(_('QQ'), max_length=50, blank=True, null=True)
    birthday = models.DateField(_('生日'), blank=True, null=True)
    address = models.TextField(_('地址'), blank=True, null=True)
    is_primary = models.BooleanField(_('是否主联系人'), default=False)
    is_decision_maker = models.BooleanField(_('是否决策人'), default=False)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('联系人')
        verbose_name_plural = _('联系人管理')
        db_table = 'crm_contact'
        ordering = ['-is_primary', 'name']

    def __str__(self):
        return self.name


class FollowUp(models.Model):
    class FollowUpType(models.TextChoices):
        VISIT = 'visit', _('上门拜访')
        PHONE = 'phone', _('电话沟通')
        EMAIL = 'email', _('邮件往来')
        WECHAT = 'wechat', _('微信沟通')
        MEETING = 'meeting', _('会议交流')
        OTHER = 'other', _('其他')
    
    class Result(models.TextChoices):
        INTERESTED = 'interested', _('有兴趣')
        NEGOTIATING = 'negotiating', _('洽谈中')
        PENDING = 'pending', _('待定')
        NO_INTEREST = 'no_interest', _('无兴趣')
        REJECTED = 'rejected', _('拒绝')

    lead = models.ForeignKey(
        Lead,
        on_delete=models.SET_NULL,
        verbose_name=_('相关线索'),
        related_name='followups',
        blank=True,
        null=True
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        verbose_name=_('相关客户'),
        related_name='followups',
        blank=True,
        null=True
    )
    followup_type = models.CharField(
        _('跟进方式'),
        max_length=20,
        choices=FollowUpType.choices,
        default=FollowUpType.PHONE
    )
    contact_person = models.CharField(_('联系对象'), max_length=100, blank=True, null=True)
    followup_date = models.DateTimeField(_('跟进时间'))
    next_followup_date = models.DateField(_('下次跟进日期'), blank=True, null=True)
    content = models.TextField(_('跟进内容'))
    result = models.CharField(
        _('跟进结果'),
        max_length=20,
        choices=Result.choices,
        blank=True,
        null=True
    )
    duration_minutes = models.IntegerField(_('沟通时长(分钟)'), blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('跟进人'),
        related_name='followups',
        blank=True,
        null=True
    )
    attachments = models.FileField(
        _('附件'),
        upload_to='followups/',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('跟进记录')
        verbose_name_plural = _('跟进记录管理')
        db_table = 'crm_followup'
        ordering = ['-followup_date']

    def __str__(self):
        return f"{self.followup_date} - {self.get_followup_type_display()}"


class Contract(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', _('草稿')
        PENDING_REVIEW = 'pending_review', _('待审核')
        REVIEWING = 'reviewing', _('审核中')
        APPROVED = 'approved', _('已通过')
        REJECTED = 'rejected', _('已驳回')
        SIGNED = 'signed', _('已签约')
        EXECUTING = 'executing', _('执行中')
        COMPLETED = 'completed', _('已完成')
        TERMINATED = 'terminated', _('已终止')
        EXPIRED = 'expired', _('已过期')

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        verbose_name=_('客户'),
        related_name='contracts'
    )
    contract_no = models.CharField(_('合同编号'), max_length=50, unique=True)
    name = models.CharField(_('合同名称'), max_length=200)
    contract_type = models.CharField(_('合同类型'), max_length=100, blank=True, null=True)
    amount = models.DecimalField(_('合同金额'), max_digits=15, decimal_places=2)
    paid_amount = models.DecimalField(_('已收金额'), max_digits=15, decimal_places=2, default=0)
    start_date = models.DateField(_('开始日期'), blank=True, null=True)
    end_date = models.DateField(_('结束日期'), blank=True, null=True)
    sign_date = models.DateField(_('签约日期'), blank=True, null=True)
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )
    salesperson = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('销售代表'),
        related_name='sales_contracts',
        blank=True,
        null=True
    )
    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.SET_NULL,
        verbose_name=_('销售区域'),
        related_name='contracts',
        blank=True,
        null=True
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('审核人'),
        related_name='reviewed_contracts',
        blank=True,
        null=True
    )
    review_date = models.DateTimeField(_('审核时间'), blank=True, null=True)
    review_comments = models.TextField(_('审核意见'), blank=True, null=True)
    contact_person = models.CharField(_('联系人'), max_length=100, blank=True, null=True)
    contact_phone = models.CharField(_('联系电话'), max_length=50, blank=True, null=True)
    content = models.TextField(_('合同内容摘要'), blank=True, null=True)
    terms = models.TextField(_('合同条款'), blank=True, null=True)
    attachments = models.FileField(
        _('合同附件'),
        upload_to='contracts/',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('创建人'),
        related_name='created_contracts',
        blank=True,
        null=True
    )
    is_duplicate_checked = models.BooleanField(_('是否已查重'), default=False)
    duplicate_check_result = models.TextField(_('查重结果'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('合同订单')
        verbose_name_plural = _('合同订单管理')
        db_table = 'crm_contract'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.contract_no} - {self.name}"


class ServiceTicket(models.Model):
    class Status(models.TextChoices):
        OPEN = 'open', _('待处理')
        ASSIGNED = 'assigned', _('已分配')
        PROCESSING = 'processing', _('处理中')
        PENDING_CUSTOMER = 'pending_customer', _('待客户确认')
        RESOLVED = 'resolved', _('已解决')
        CLOSED = 'closed', _('已关闭')
    
    class Priority(models.TextChoices):
        CRITICAL = 'critical', _('紧急')
        HIGH = 'high', _('高')
        MEDIUM = 'medium', _('中')
        LOW = 'low', _('低')
    
    class ServiceType(models.TextChoices):
        INSTALLATION = 'installation', _('安装服务')
        MAINTENANCE = 'maintenance', _('维护服务')
        REPAIR = 'repair', _('维修服务')
        CONSULTING = 'consulting', _('咨询服务')
        TRAINING = 'training', _('培训服务')
        COMPLAINT = 'complaint', _('投诉处理')
        OTHER = 'other', _('其他')

    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        verbose_name=_('客户'),
        related_name='service_tickets'
    )
    contract = models.ForeignKey(
        Contract,
        on_delete=models.SET_NULL,
        verbose_name=_('相关合同'),
        related_name='service_tickets',
        blank=True,
        null=True
    )
    ticket_no = models.CharField(_('工单编号'), max_length=50, unique=True)
    title = models.CharField(_('工单标题'), max_length=200)
    service_type = models.CharField(
        _('服务类型'),
        max_length=20,
        choices=ServiceType.choices,
        default=ServiceType.MAINTENANCE
    )
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN
    )
    priority = models.CharField(
        _('优先级'),
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM
    )
    contact_person = models.CharField(_('联系人'), max_length=100, blank=True, null=True)
    contact_phone = models.CharField(_('联系电话'), max_length=50, blank=True, null=True)
    description = models.TextField(_('问题描述'))
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('分配给'),
        related_name='assigned_service_tickets',
        blank=True,
        null=True
    )
    response_deadline = models.DateTimeField(_('响应截止时间'), blank=True, null=True)
    resolve_deadline = models.DateTimeField(_('解决截止时间'), blank=True, null=True)
    actual_start_time = models.DateTimeField(_('实际开始时间'), blank=True, null=True)
    actual_end_time = models.DateTimeField(_('实际结束时间'), blank=True, null=True)
    resolution = models.TextField(_('解决方案'), blank=True, null=True)
    satisfaction_rating = models.IntegerField(_('满意度评分'), blank=True, null=True)
    satisfaction_comments = models.TextField(_('满意度评价'), blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('创建人'),
        related_name='created_service_tickets',
        blank=True,
        null=True
    )
    attachments = models.FileField(
        _('附件'),
        upload_to='services/',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('售后服务工单')
        verbose_name_plural = _('售后服务工单管理')
        db_table = 'crm_service_ticket'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.ticket_no} - {self.title}"


class ServiceProgress(models.Model):
    service_ticket = models.ForeignKey(
        ServiceTicket,
        on_delete=models.CASCADE,
        verbose_name=_('服务工单'),
        related_name='progress_records'
    )
    action = models.CharField(_('操作动作'), max_length=200)
    content = models.TextField(_('操作内容'))
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('操作人'),
        related_name='service_progress',
        blank=True,
        null=True
    )
    attachments = models.FileField(
        _('附件'),
        upload_to='service_progress/',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(_('操作时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('服务进度记录')
        verbose_name_plural = _('服务进度记录')
        db_table = 'crm_service_progress'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.service_ticket.ticket_no} - {self.action}"
