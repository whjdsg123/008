from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _


class Role(models.Model):
    class RoleCode(models.TextChoices):
        ADMIN = 'admin', _('系统管理员')
        SALES_DIRECTOR = 'sales_director', _('销售总监')
        SALES_MANAGER = 'sales_manager', _('销售经理')
        SALESPERSON = 'salesperson', _('销售代表')
        FINANCE = 'finance', _('财务人员')
        SERVICE = 'service', _('售后服务')
        
    name = models.CharField(_('角色名称'), max_length=50)
    code = models.CharField(_('角色代码'), max_length=30, unique=True, choices=RoleCode.choices)
    description = models.TextField(_('角色描述'), blank=True, null=True)
    permissions = models.JSONField(_('权限配置'), default=dict, blank=True)
    is_active = models.BooleanField(_('是否启用'), default=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('角色')
        verbose_name_plural = _('角色管理')
        db_table = 'sys_role'

    def __str__(self):
        return self.name


class SalesRegion(models.Model):
    name = models.CharField(_('区域名称'), max_length=100)
    code = models.CharField(_('区域代码'), max_length=20, unique=True)
    description = models.TextField(_('区域描述'), blank=True, null=True)
    manager = models.ForeignKey(
        'core.User',
        on_delete=models.SET_NULL,
        verbose_name=_('区域负责人'),
        related_name='managed_regions',
        blank=True,
        null=True
    )
    budget_limit = models.DecimalField(
        _('预算上限'),
        max_digits=15,
        decimal_places=2,
        default=0
    )
    is_active = models.BooleanField(_('是否启用'), default=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('销售区域')
        verbose_name_plural = _('销售区域管理')
        db_table = 'sys_sales_region'
        ordering = ['code']

    def __str__(self):
        return self.name


class User(AbstractUser):
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        verbose_name=_('角色'),
        related_name='users',
        blank=True,
        null=True
    )
    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.SET_NULL,
        verbose_name=_('所属销售区域'),
        related_name='users',
        blank=True,
        null=True
    )
    phone = models.CharField(_('手机号'), max_length=20, blank=True, null=True)
    avatar = models.ImageField(
        _('头像'),
        upload_to='avatars/',
        blank=True,
        null=True
    )
    
    class Meta:
        verbose_name = _('用户')
        verbose_name_plural = _('用户管理')
        db_table = 'sys_user'
        ordering = ['-date_joined']

    def __str__(self):
        return f"{self.get_full_name() or self.username}"
    
    @property
    def level(self):
        role_level_map = {
            Role.RoleCode.ADMIN: 5,
            Role.RoleCode.SALES_DIRECTOR: 4,
            Role.RoleCode.SALES_MANAGER: 3,
            Role.RoleCode.SALESPERSON: 2,
            Role.RoleCode.FINANCE: 3,
            Role.RoleCode.SERVICE: 2,
        }
        if self.role:
            return role_level_map.get(self.role.code, 1)
        return 1


class UserProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('用户'),
        related_name='profile'
    )
    department = models.CharField(_('部门'), max_length=100, blank=True, null=True)
    position = models.CharField(_('职位'), max_length=100, blank=True, null=True)
    employee_id = models.CharField(_('工号'), max_length=50, blank=True, null=True)
    birth_date = models.DateField(_('出生日期'), blank=True, null=True)
    entry_date = models.DateField(_('入职日期'), blank=True, null=True)
    address = models.TextField(_('地址'), blank=True, null=True)
    emergency_contact = models.CharField(_('紧急联系人'), max_length=50, blank=True, null=True)
    emergency_phone = models.CharField(_('紧急联系电话'), max_length=20, blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('用户资料')
        verbose_name_plural = _('用户资料管理')
        db_table = 'sys_user_profile'

    def __str__(self):
        return f"{self.user} - 资料"
