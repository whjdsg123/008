from django.db import models
from django.utils.translation import gettext_lazy as _
from core.models import User, SalesRegion
from crm.models import Customer, Contract


class SalesAchievement(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', _('草稿')
        SUBMITTED = 'submitted', _('已提交')
        DUPLICATE_CHECKED = 'duplicate_checked', _('已查重')
        PENDING_REVIEW = 'pending_review', _('待审核')
        REVIEWING = 'reviewing', _('审核中')
        APPROVED = 'approved', _('已通过')
        REJECTED = 'rejected', _('已驳回')
        REVISED = 'revised', _('已修改重提')

    achievement_no = models.CharField(_('成果编号'), max_length=50, unique=True)
    title = models.CharField(_('成果标题'), max_length=200)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        verbose_name=_('客户'),
        related_name='sales_achievements'
    )
    contract = models.ForeignKey(
        Contract,
        on_delete=models.SET_NULL,
        verbose_name=_('关联合同'),
        related_name='sales_achievements',
        blank=True,
        null=True
    )
    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.SET_NULL,
        verbose_name=_('销售区域'),
        related_name='sales_achievements',
        blank=True,
        null=True
    )
    amount = models.DecimalField(_('成果金额'), max_digits=15, decimal_places=2)
    achieved_at = models.DateField(_('成果日期'))
    salesperson = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('销售代表'),
        related_name='sales_achievements'
    )
    team_members = models.ManyToManyField(
        User,
        verbose_name=_('团队成员'),
        related_name='team_achievements',
        blank=True
    )
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )
    description = models.TextField(_('成果描述'))
    products_sold = models.TextField(_('销售产品/服务'), blank=True, null=True)
    sales_method = models.CharField(_('销售方式'), max_length=100, blank=True, null=True)
    competitor_info = models.TextField(_('竞争对手信息'), blank=True, null=True)
    key_success_factors = models.TextField(_('关键成功因素'), blank=True, null=True)
    expected_commission = models.DecimalField(
        _('预估提成'),
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True
    )
    actual_commission = models.DecimalField(
        _('实际提成'),
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True
    )
    is_duplicate = models.BooleanField(_('是否重复'), default=False)
    duplicate_check_date = models.DateTimeField(_('查重时间'), blank=True, null=True)
    duplicate_check_result = models.TextField(_('查重结果'), blank=True, null=True)
    duplicate_with = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        verbose_name=_('重复记录'),
        related_name='duplicates',
        blank=True,
        null=True
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('审核人'),
        related_name='reviewed_achievements',
        blank=True,
        null=True
    )
    reviewed_at = models.DateTimeField(_('审核时间'), blank=True, null=True)
    review_comments = models.TextField(_('审核意见'), blank=True, null=True)
    attachments = models.FileField(
        _('附件'),
        upload_to='sales_achievements/',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('创建人'),
        related_name='created_achievements',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('销售成果')
        verbose_name_plural = _('销售成果管理')
        db_table = 'sales_achievement'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.achievement_no} - {self.title}"


class DuplicateCheckRule(models.Model):
    class MatchField(models.TextChoices):
        CUSTOMER_NAME = 'customer_name', _('客户名称')
        CUSTOMER_PHONE = 'customer_phone', _('客户电话')
        CUSTOMER_EMAIL = 'customer_email', _('客户邮箱')
        CONTRACT_AMOUNT = 'contract_amount', _('合同金额')
        ACHIEVEMENT_DATE = 'achievement_date', _('成果日期')
        PRODUCT_NAME = 'product_name', _('产品名称')
        SALESPERSON = 'salesperson', _('销售代表')

    name = models.CharField(_('规则名称'), max_length=100)
    code = models.CharField(_('规则代码'), max_length=50, unique=True)
    match_fields = models.JSONField(_('匹配字段'), default=list)
    similarity_threshold = models.DecimalField(
        _('相似度阈值'),
        max_digits=5,
        decimal_places=2,
        default=0.8
    )
    description = models.TextField(_('规则描述'), blank=True, null=True)
    is_active = models.BooleanField(_('是否启用'), default=True)
    priority = models.IntegerField(_('优先级'), default=0)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('查重规则')
        verbose_name_plural = _('查重规则管理')
        db_table = 'sales_duplicate_check_rule'
        ordering = ['-priority']

    def __str__(self):
        return self.name


class DuplicateCheckLog(models.Model):
    achievement = models.ForeignKey(
        SalesAchievement,
        on_delete=models.CASCADE,
        verbose_name=_('销售成果'),
        related_name='duplicate_check_logs'
    )
    rule = models.ForeignKey(
        DuplicateCheckRule,
        on_delete=models.SET_NULL,
        verbose_name=_('查重规则'),
        related_name='check_logs',
        blank=True,
        null=True
    )
    potential_duplicate = models.ForeignKey(
        SalesAchievement,
        on_delete=models.SET_NULL,
        verbose_name=_('潜在重复记录'),
        related_name='potential_duplicate_logs',
        blank=True,
        null=True
    )
    similarity_score = models.DecimalField(
        _('相似度分数'),
        max_digits=5,
        decimal_places=2,
        default=0
    )
    match_details = models.JSONField(_('匹配详情'), default=dict)
    is_confirmed_duplicate = models.BooleanField(_('是否确认重复'), default=False)
    confirmed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('确认人'),
        related_name='duplicate_confirmations',
        blank=True,
        null=True
    )
    confirmed_at = models.DateTimeField(_('确认时间'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('查重日志')
        verbose_name_plural = _('查重日志')
        db_table = 'sales_duplicate_check_log'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.achievement.achievement_no} - 查重记录"


class AchievementReview(models.Model):
    class ReviewAction(models.TextChoices):
        SUBMIT = 'submit', _('提交审核')
        REVIEW = 'review', _('审核中')
        APPROVE = 'approve', _('通过')
        REJECT = 'reject', _('驳回')
        REVISE = 'revise', _('修改重提')
        CANCEL = 'cancel', _('取消')

    achievement = models.ForeignKey(
        SalesAchievement,
        on_delete=models.CASCADE,
        verbose_name=_('销售成果'),
        related_name='review_history'
    )
    review_action = models.CharField(
        _('审核动作'),
        max_length=20,
        choices=ReviewAction.choices
    )
    from_status = models.CharField(_('原状态'), max_length=20)
    to_status = models.CharField(_('目标状态'), max_length=20)
    comments = models.TextField(_('审核意见'))
    reviewer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('操作人'),
        related_name='review_actions',
        blank=True,
        null=True
    )
    attachments = models.FileField(
        _('附件'),
        upload_to='reviews/',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(_('操作时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('审核记录')
        verbose_name_plural = _('审核记录')
        db_table = 'sales_achievement_review'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.achievement.achievement_no} - {self.get_review_action_display()}"


class SalesCommission(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', _('待计算')
        CALCULATED = 'calculated', _('已计算')
        PENDING_APPROVAL = 'pending_approval', _('待审批')
        APPROVED = 'approved', _('已审批')
        PAID = 'paid', _('已发放')

    achievement = models.ForeignKey(
        SalesAchievement,
        on_delete=models.CASCADE,
        verbose_name=_('销售成果'),
        related_name='commissions'
    )
    salesperson = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('销售代表'),
        related_name='commissions'
    )
    amount = models.DecimalField(_('提成金额'), max_digits=12, decimal_places=2)
    commission_rate = models.DecimalField(_('提成比例'), max_digits=5, decimal_places=4)
    tax_amount = models.DecimalField(_('税额'), max_digits=12, decimal_places=2, default=0)
    net_amount = models.DecimalField(_('实发金额'), max_digits=12, decimal_places=2)
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )
    calculation_date = models.DateField(_('计算日期'), blank=True, null=True)
    approval_date = models.DateField(_('审批日期'), blank=True, null=True)
    payment_date = models.DateField(_('发放日期'), blank=True, null=True)
    calculated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('计算人'),
        related_name='calculated_commissions',
        blank=True,
        null=True
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('审批人'),
        related_name='approved_commissions',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('销售提成')
        verbose_name_plural = _('销售提成管理')
        db_table = 'sales_commission'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.salesperson} - {self.amount}"


class Product(models.Model):
    class ProductType(models.TextChoices):
        PHYSICAL = 'physical', _('实物产品')
        SERVICE = 'service', _('服务产品')
        LICENSE = 'license', _('授权许可')
        SUBSCRIPTION = 'subscription', _('订阅服务')
        OTHER = 'other', _('其他')

    name = models.CharField(_('产品名称'), max_length=200)
    code = models.CharField(_('产品编码'), max_length=50, unique=True)
    product_type = models.CharField(
        _('产品类型'),
        max_length=20,
        choices=ProductType.choices,
        default=ProductType.PHYSICAL
    )
    category = models.CharField(_('产品类别'), max_length=100, blank=True, null=True)
    description = models.TextField(_('产品描述'), blank=True, null=True)
    unit = models.CharField(_('计量单位'), max_length=20, default='个')
    unit_price = models.DecimalField(_('标准单价'), max_digits=12, decimal_places=2, default=0)
    cost_price = models.DecimalField(_('成本价'), max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    is_active = models.BooleanField(_('是否启用'), default=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('产品服务')
        verbose_name_plural = _('产品服务管理')
        db_table = 'sales_product'
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class AchievementProduct(models.Model):
    achievement = models.ForeignKey(
        SalesAchievement,
        on_delete=models.CASCADE,
        verbose_name=_('销售成果'),
        related_name='products'
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        verbose_name=_('产品'),
        related_name='achievement_products',
        blank=True,
        null=True
    )
    product_name = models.CharField(_('产品名称'), max_length=200)
    product_code = models.CharField(_('产品编码'), max_length=50, blank=True, null=True)
    quantity = models.DecimalField(_('数量'), max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField(_('单价'), max_digits=12, decimal_places=2)
    discount_rate = models.DecimalField(
        _('折扣率'),
        max_digits=5,
        decimal_places=4,
        default=1,
        blank=True,
        null=True
    )
    amount = models.DecimalField(_('金额'), max_digits=15, decimal_places=2)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('成果产品明细')
        verbose_name_plural = _('成果产品明细')
        db_table = 'sales_achievement_product'
        ordering = ['id']

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"
