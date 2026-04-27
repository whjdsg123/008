from django.db import models
from django.utils.translation import gettext_lazy as _
from core.models import User, SalesRegion


class ExpenseCategory(models.Model):
    name = models.CharField(_('费用类别'), max_length=50)
    code = models.CharField(_('类别代码'), max_length=20, unique=True)
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        verbose_name=_('父级类别'),
        related_name='children',
        blank=True,
        null=True
    )
    description = models.TextField(_('描述'), blank=True, null=True)
    is_active = models.BooleanField(_('是否启用'), default=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('费用类别')
        verbose_name_plural = _('费用类别管理')
        db_table = 'budget_expense_category'
        ordering = ['code']

    def __str__(self):
        return self.name


class BudgetPeriod(models.Model):
    class PeriodType(models.TextChoices):
        MONTHLY = 'monthly', _('月度')
        QUARTERLY = 'quarterly', _('季度')
        YEARLY = 'yearly', _('年度')

    name = models.CharField(_('预算周期名称'), max_length=100)
    period_type = models.CharField(
        _('周期类型'),
        max_length=20,
        choices=PeriodType.choices,
        default=PeriodType.MONTHLY
    )
    start_date = models.DateField(_('开始日期'))
    end_date = models.DateField(_('结束日期'))
    is_active = models.BooleanField(_('是否当前周期'), default=False)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('预算周期')
        verbose_name_plural = _('预算周期管理')
        db_table = 'budget_period'
        ordering = ['-start_date']

    def __str__(self):
        return self.name


class Budget(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', _('草稿')
        PENDING_APPROVAL = 'pending_approval', _('待审批')
        APPROVED = 'approved', _('已审批')
        FROZEN = 'frozen', _('已冻结')
        EXPIRED = 'expired', _('已过期')

    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.CASCADE,
        verbose_name=_('销售区域'),
        related_name='budgets'
    )
    period = models.ForeignKey(
        BudgetPeriod,
        on_delete=models.CASCADE,
        verbose_name=_('预算周期'),
        related_name='budgets'
    )
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.SET_NULL,
        verbose_name=_('预算类别'),
        related_name='budgets',
        blank=True,
        null=True
    )
    name = models.CharField(_('预算名称'), max_length=200)
    total_amount = models.DecimalField(_('预算总额'), max_digits=15, decimal_places=2)
    used_amount = models.DecimalField(_('已使用金额'), max_digits=15, decimal_places=2, default=0)
    frozen_amount = models.DecimalField(_('已冻结金额'), max_digits=15, decimal_places=2, default=0)
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )
    description = models.TextField(_('预算说明'), blank=True, null=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('创建人'),
        related_name='created_budgets',
        blank=True,
        null=True
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('审批人'),
        related_name='approved_budgets',
        blank=True,
        null=True
    )
    approved_at = models.DateTimeField(_('审批时间'), blank=True, null=True)
    frozen_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('冻结人'),
        related_name='frozen_budgets',
        blank=True,
        null=True
    )
    frozen_at = models.DateTimeField(_('冻结时间'), blank=True, null=True)
    freeze_reason = models.TextField(_('冻结原因'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('销售预算')
        verbose_name_plural = _('销售预算管理')
        db_table = 'budget_budget'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['sales_region', 'period', 'category'],
                name='unique_budget_region_period_category'
            )
        ]

    def __str__(self):
        return f"{self.sales_region.name} - {self.name}"
    
    @property
    def remaining_amount(self):
        return self.total_amount - self.used_amount - self.frozen_amount
    
    @property
    def available_amount(self):
        return self.total_amount - self.used_amount
    
    def freeze_amount(self, amount, reason, user):
        if amount > self.available_amount:
            raise ValueError('冻结金额不能超过可用预算')
        self.frozen_amount += amount
        self.freeze_reason = reason
        self.frozen_by = user
        self.frozen_at = models.functions.Now()
        self.save()
    
    def unlock_amount(self, amount):
        if amount > self.frozen_amount:
            raise ValueError('解锁金额不能超过已冻结金额')
        self.frozen_amount -= amount
        self.save()


class BudgetAdjustment(models.Model):
    class AdjustmentType(models.TextChoices):
        INCREASE = 'increase', _('增加')
        DECREASE = 'decrease', _('减少')
        TRANSFER_IN = 'transfer_in', _('转入')
        TRANSFER_OUT = 'transfer_out', _('转出')

    budget = models.ForeignKey(
        Budget,
        on_delete=models.CASCADE,
        verbose_name=_('预算'),
        related_name='adjustments'
    )
    adjustment_type = models.CharField(
        _('调整类型'),
        max_length=20,
        choices=AdjustmentType.choices
    )
    amount = models.DecimalField(_('调整金额'), max_digits=15, decimal_places=2)
    before_amount = models.DecimalField(_('调整前金额'), max_digits=15, decimal_places=2)
    after_amount = models.DecimalField(_('调整后金额'), max_digits=15, decimal_places=2)
    reason = models.TextField(_('调整原因'))
    related_budget = models.ForeignKey(
        Budget,
        on_delete=models.SET_NULL,
        verbose_name=_('关联预算'),
        related_name='related_adjustments',
        blank=True,
        null=True
    )
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('审批人'),
        related_name='budget_adjustments',
        blank=True,
        null=True
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('创建人'),
        related_name='created_adjustments',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('预算调整记录')
        verbose_name_plural = _('预算调整记录')
        db_table = 'budget_adjustment'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.budget.name} - {self.get_adjustment_type_display()}"


class ExpenseClaim(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', _('草稿')
        SUBMITTED = 'submitted', _('已提交')
        PENDING_APPROVAL = 'pending_approval', _('待审批')
        APPROVED = 'approved', _('已审批')
        REJECTED = 'rejected', _('已驳回')
        PAID = 'paid', _('已支付')
        CANCELLED = 'cancelled', _('已取消')

    claim_no = models.CharField(_('报销单号'), max_length=50, unique=True)
    title = models.CharField(_('报销标题'), max_length=200)
    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.SET_NULL,
        verbose_name=_('所属销售区域'),
        related_name='expense_claims',
        blank=True,
        null=True
    )
    budget = models.ForeignKey(
        Budget,
        on_delete=models.SET_NULL,
        verbose_name=_('关联预算'),
        related_name='expense_claims',
        blank=True,
        null=True
    )
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.SET_NULL,
        verbose_name=_('费用类别'),
        related_name='expense_claims',
        blank=True,
        null=True
    )
    applicant = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('申请人'),
        related_name='submitted_claims'
    )
    total_amount = models.DecimalField(_('报销总金额'), max_digits=15, decimal_places=2)
    paid_amount = models.DecimalField(_('已支付金额'), max_digits=15, decimal_places=2, default=0)
    currency = models.CharField(_('币种'), max_length=10, default='CNY')
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )
    expense_date = models.DateField(_('费用发生日期'), blank=True, null=True)
    description = models.TextField(_('费用说明'))
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('审批人'),
        related_name='approved_claims',
        blank=True,
        null=True
    )
    approved_at = models.DateTimeField(_('审批时间'), blank=True, null=True)
    approval_comments = models.TextField(_('审批意见'), blank=True, null=True)
    finance_approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('财务审批人'),
        related_name='finance_approved_claims',
        blank=True,
        null=True
    )
    finance_approved_at = models.DateTimeField(_('财务审批时间'), blank=True, null=True)
    paid_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('支付人'),
        related_name='paid_claims',
        blank=True,
        null=True
    )
    paid_at = models.DateTimeField(_('支付时间'), blank=True, null=True)
    payment_method = models.CharField(_('支付方式'), max_length=50, blank=True, null=True)
    bank_account = models.CharField(_('收款账户'), max_length=100, blank=True, null=True)
    bank_name = models.CharField(_('开户银行'), max_length=100, blank=True, null=True)
    account_name = models.CharField(_('账户名称'), max_length=100, blank=True, null=True)
    attachments = models.FileField(
        _('附件'),
        upload_to='expenses/',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    budget_check_passed = models.BooleanField(_('预算检查通过'), default=False)
    budget_check_message = models.TextField(_('预算检查结果'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('费用报销单')
        verbose_name_plural = _('费用报销单管理')
        db_table = 'budget_expense_claim'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.claim_no} - {self.title}"
    
    def check_budget(self):
        if not self.budget:
            self.budget_check_passed = False
            self.budget_check_message = '未关联预算'
            return False
        
        if self.budget.status != Budget.Status.APPROVED:
            self.budget_check_passed = False
            self.budget_check_message = f'预算状态为{self.budget.get_status_display()}，无法报销'
            return False
        
        if self.budget.period and not self.budget.period.is_active:
            self.budget_check_passed = False
            self.budget_check_message = '预算周期已过期'
            return False
        
        if self.total_amount > self.budget.remaining_amount:
            self.budget_check_passed = False
            self.budget_check_message = (
                f'预算不足！当前预算剩余{self.budget.remaining_amount}元，'
                f'申请金额{self.total_amount}元，超出{self.total_amount - self.budget.remaining_amount}元'
            )
            return False
        
        self.budget_check_passed = True
        self.budget_check_message = '预算检查通过'
        return True


class ExpenseItem(models.Model):
    expense_claim = models.ForeignKey(
        ExpenseClaim,
        on_delete=models.CASCADE,
        verbose_name=_('报销单'),
        related_name='items'
    )
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.SET_NULL,
        verbose_name=_('费用类别'),
        related_name='items',
        blank=True,
        null=True
    )
    name = models.CharField(_('费用项目'), max_length=200)
    description = models.TextField(_('费用说明'), blank=True, null=True)
    expense_date = models.DateField(_('发生日期'))
    quantity = models.DecimalField(_('数量'), max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField(_('单价'), max_digits=12, decimal_places=2, default=0)
    amount = models.DecimalField(_('金额'), max_digits=15, decimal_places=2)
    tax_rate = models.DecimalField(_('税率'), max_digits=5, decimal_places=2, default=0, blank=True, null=True)
    tax_amount = models.DecimalField(_('税额'), max_digits=12, decimal_places=2, default=0, blank=True, null=True)
    invoice_no = models.CharField(_('发票号码'), max_length=50, blank=True, null=True)
    invoice_type = models.CharField(_('发票类型'), max_length=50, blank=True, null=True)
    attachments = models.FileField(
        _('附件'),
        upload_to='expense_items/',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('报销明细项')
        verbose_name_plural = _('报销明细')
        db_table = 'budget_expense_item'
        ordering = ['id']

    def __str__(self):
        return self.name


class BudgetFreezeLog(models.Model):
    class Action(models.TextChoices):
        FREEZE = 'freeze', _('冻结')
        UNFREEZE = 'unfreeze', _('解冻')
        USE = 'use', _('使用')

    budget = models.ForeignKey(
        Budget,
        on_delete=models.CASCADE,
        verbose_name=_('预算'),
        related_name='freeze_logs'
    )
    action = models.CharField(
        _('操作类型'),
        max_length=20,
        choices=Action.choices
    )
    amount = models.DecimalField(_('操作金额'), max_digits=15, decimal_places=2)
    before_frozen = models.DecimalField(_('操作前冻结金额'), max_digits=15, decimal_places=2)
    after_frozen = models.DecimalField(_('操作后冻结金额'), max_digits=15, decimal_places=2)
    before_used = models.DecimalField(_('操作前已使用'), max_digits=15, decimal_places=2)
    after_used = models.DecimalField(_('操作后已使用'), max_digits=15, decimal_places=2)
    reason = models.TextField(_('操作原因'))
    related_claim = models.ForeignKey(
        ExpenseClaim,
        on_delete=models.SET_NULL,
        verbose_name=_('关联报销单'),
        related_name='freeze_logs',
        blank=True,
        null=True
    )
    operator = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('操作人'),
        related_name='freeze_logs',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(_('操作时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('预算冻结日志')
        verbose_name_plural = _('预算冻结日志')
        db_table = 'budget_freeze_log'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.budget.name} - {self.get_action_display()}"
