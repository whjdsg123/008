from django.db import models
from django.utils.translation import gettext_lazy as _
from core.models import User, SalesRegion


class MeetingRoom(models.Model):
    class RoomType(models.TextChoices):
        RECEPTION = 'reception', _('客户接待室')
        DEMO = 'demo', _('产品演示室')
        CONFERENCE = 'conference', _('会议室')
        TRAINING = 'training', _('培训室')
        INTERVIEW = 'interview', _('面试室')
    
    class EquipmentStatus(models.TextChoices):
        GOOD = 'good', _('良好')
        NEED_MAINTENANCE = 'need_maintenance', _('需维护')
        UNDER_MAINTENANCE = 'under_maintenance', _('维护中')
        OUT_OF_SERVICE = 'out_of_service', _('停用')

    name = models.CharField(_('房间名称'), max_length=100)
    code = models.CharField(_('房间代码'), max_length=30, unique=True)
    room_type = models.CharField(
        _('房间类型'),
        max_length=20,
        choices=RoomType.choices,
        default=RoomType.CONFERENCE
    )
    floor = models.CharField(_('楼层'), max_length=20, blank=True, null=True)
    location = models.CharField(_('位置描述'), max_length=200, blank=True, null=True)
    capacity = models.IntegerField(_('容纳人数'), default=0)
    area = models.DecimalField(
        _('面积(平方米)'),
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True
    )
    min_reserve_level = models.IntegerField(
        _('最低预约职级'),
        help_text=_('用户级别：1普通 2销售 3经理 4总监 5管理员'),
        default=2
    )
    equipment = models.JSONField(_('设备配置'), default=list, blank=True)
    equipment_status = models.CharField(
        _('设备状态'),
        max_length=20,
        choices=EquipmentStatus.choices,
        default=EquipmentStatus.GOOD
    )
    description = models.TextField(_('房间描述'), blank=True, null=True)
    qr_code = models.ImageField(
        _('签到二维码'),
        upload_to='qrcodes/',
        blank=True,
        null=True
    )
    image = models.ImageField(
        _('房间图片'),
        upload_to='meeting_rooms/',
        blank=True,
        null=True
    )
    booking_notice = models.TextField(_('预订须知'), blank=True, null=True)
    is_active = models.BooleanField(_('是否可用'), default=True)
    requires_approval = models.BooleanField(_('是否需要审批'), default=False)
    approval_level = models.IntegerField(
        _('审批职级'),
        help_text=_('需要什么职级审批'),
        default=3,
        blank=True,
        null=True
    )
    sales_region = models.ForeignKey(
        SalesRegion,
        on_delete=models.SET_NULL,
        verbose_name=_('所属销售区域'),
        related_name='meeting_rooms',
        blank=True,
        null=True
    )
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('会议室')
        verbose_name_plural = _('会议室管理')
        db_table = 'meeting_room'
        ordering = ['code']

    def __str__(self):
        return f"{self.name} ({self.get_room_type_display()})"
    
    def can_reserve(self, user):
        if user.is_superuser:
            return True
        return user.level >= self.min_reserve_level


class BookingRule(models.Model):
    name = models.CharField(_('规则名称'), max_length=100)
    code = models.CharField(_('规则代码'), max_length=50, unique=True)
    room_type = models.CharField(
        _('房间类型'),
        max_length=20,
        choices=MeetingRoom.RoomType.choices,
        blank=True,
        null=True
    )
    min_booking_duration = models.IntegerField(
        _('最短预订时长(分钟)'),
        default=30
    )
    max_booking_duration = models.IntegerField(
        _('最长预订时长(分钟)'),
        default=240
    )
    max_advance_days = models.IntegerField(
        _('最长提前预订天数'),
        default=30
    )
    min_advance_hours = models.IntegerField(
        _('最短提前预订小时数'),
        default=1
    )
    allowed_weekdays = models.JSONField(
        _('允许预订星期'),
        default=list,
        help_text=_('1-7 表示周一到周日')
    )
    start_time = models.TimeField(_('每天开始时间'), default='08:00')
    end_time = models.TimeField(_('每天结束时间'), default='20:00')
    is_active = models.BooleanField(_('是否启用'), default=True)
    description = models.TextField(_('规则描述'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('预订规则')
        verbose_name_plural = _('预订规则管理')
        db_table = 'meeting_booking_rule'
        ordering = ['id']

    def __str__(self):
        return self.name


class Booking(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', _('草稿')
        PENDING_APPROVAL = 'pending_approval', _('待审批')
        APPROVED = 'approved', _('已审批')
        CONFIRMED = 'confirmed', _('已确认')
        CHECKED_IN = 'checked_in', _('已签到')
        COMPLETED = 'completed', _('已完成')
        CANCELLED = 'cancelled', _('已取消')
        REJECTED = 'rejected', _('已拒绝')

    booking_no = models.CharField(_('预订编号'), max_length=50, unique=True)
    room = models.ForeignKey(
        MeetingRoom,
        on_delete=models.CASCADE,
        verbose_name=_('会议室'),
        related_name='bookings'
    )
    title = models.CharField(_('会议主题'), max_length=200)
    description = models.TextField(_('会议描述'), blank=True, null=True)
    organizer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name=_('组织者'),
        related_name='organized_bookings'
    )
    participants = models.ManyToManyField(
        User,
        verbose_name=_('参会人'),
        related_name='participated_bookings',
        blank=True
    )
    external_participants = models.TextField(
        _('外部参会人'),
        blank=True,
        null=True,
        help_text=_('一行一个，格式：姓名,联系方式')
    )
    expected_attendees = models.IntegerField(_('预计参会人数'), default=0)
    start_time = models.DateTimeField(_('开始时间'))
    end_time = models.DateTimeField(_('结束时间'))
    actual_start_time = models.DateTimeField(_('实际开始时间'), blank=True, null=True)
    actual_end_time = models.DateTimeField(_('实际结束时间'), blank=True, null=True)
    use_duration = models.IntegerField(
        _('实际使用时长(分钟)'),
        blank=True,
        null=True
    )
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT
    )
    check_in_time = models.DateTimeField(_('签到时间'), blank=True, null=True)
    check_in_method = models.CharField(
        _('签到方式'),
        max_length=20,
        choices=[
            ('qrcode', _('二维码扫码')),
            ('manual', _('手动签到')),
            ('system', _('系统自动')),
        ],
        blank=True,
        null=True
    )
    check_out_time = models.DateTimeField(_('签退时间'), blank=True, null=True)
    requires_equipment = models.TextField(_('需要设备'), blank=True, null=True)
    attachments = models.FileField(
        _('附件'),
        upload_to='bookings/',
        blank=True,
        null=True
    )
    approval_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('审批人'),
        related_name='approved_bookings',
        blank=True,
        null=True
    )
    approval_time = models.DateTimeField(_('审批时间'), blank=True, null=True)
    approval_comments = models.TextField(_('审批意见'), blank=True, null=True)
    cancellation_reason = models.TextField(_('取消原因'), blank=True, null=True)
    cancelled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('取消人'),
        related_name='cancelled_bookings',
        blank=True,
        null=True
    )
    cancelled_at = models.DateTimeField(_('取消时间'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('会议室预订')
        verbose_name_plural = _('会议室预订管理')
        db_table = 'meeting_booking'
        ordering = ['-start_time']
        constraints = [
            models.UniqueConstraint(
                fields=['room', 'start_time', 'end_time'],
                condition=models.Q(status__in=['confirmed', 'checked_in', 'approved']),
                name='unique_booking_room_time'
            )
        ]

    def __str__(self):
        return f"{self.booking_no} - {self.title}"
    
    @property
    def duration_minutes(self):
        if self.start_time and self.end_time:
            return int((self.end_time - self.start_time).total_seconds() / 60)
        return 0


class CheckInLog(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        verbose_name=_('预订记录'),
        related_name='checkin_logs'
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('签到人'),
        related_name='checkin_logs',
        blank=True,
        null=True
    )
    checkin_type = models.CharField(
        _('操作类型'),
        max_length=20,
        choices=[
            ('checkin', _('签到')),
            ('checkout', _('签退')),
        ]
    )
    method = models.CharField(
        _('操作方式'),
        max_length=20,
        choices=[
            ('qrcode', _('二维码扫码')),
            ('manual', _('手动操作')),
            ('system', _('系统自动')),
        ],
        default='manual'
    )
    device_info = models.JSONField(_('设备信息'), default=dict, blank=True)
    location = models.CharField(_('位置信息'), max_length=200, blank=True, null=True)
    ip_address = models.GenericIPAddressField(_('IP地址'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('操作时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('签到记录')
        verbose_name_plural = _('签到记录')
        db_table = 'meeting_checkin_log'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.booking.booking_no} - {self.get_checkin_type_display()}"


class RoomUsageLog(models.Model):
    room = models.ForeignKey(
        MeetingRoom,
        on_delete=models.CASCADE,
        verbose_name=_('会议室'),
        related_name='usage_logs'
    )
    booking = models.ForeignKey(
        Booking,
        on_delete=models.SET_NULL,
        verbose_name=_('预订记录'),
        related_name='usage_logs',
        blank=True,
        null=True
    )
    title = models.CharField(_('使用主题'), max_length=200)
    organizer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        verbose_name=_('组织者'),
        related_name='room_usage_logs',
        blank=True,
        null=True
    )
    attendees_count = models.IntegerField(_('实际参会人数'), default=0)
    start_time = models.DateTimeField(_('开始时间'))
    end_time = models.DateTimeField(_('结束时间'))
    duration_minutes = models.IntegerField(_('使用时长(分钟)')
    equipment_used = models.JSONField(_('使用设备'), default=list, blank=True)
    equipment_status_after = models.CharField(
        _('使用后设备状态'),
        max_length=20,
        choices=MeetingRoom.EquipmentStatus.choices,
        blank=True,
        null=True
    )
    room_condition = models.TextField(_('房间状态'), blank=True, null=True)
    issues_found = models.TextField(_('发现问题'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('记录时间'), auto_now_add=True)

    class Meta:
        verbose_name = _('房间使用记录')
        verbose_name_plural = _('房间使用记录')
        db_table = 'meeting_room_usage_log'
        ordering = ['-start_time']

    def __str__(self):
        return f"{self.room.name} - {self.title}"


class Equipment(models.Model):
    class EquipmentType(models.TextChoices):
        PROJECTOR = 'projector', _('投影仪')
        TV = 'tv', _('电视/显示屏')
        WHITEBOARD = 'whiteboard', _('白板')
        MIC = 'mic', _('麦克风')
        SPEAKER = 'speaker', _('音响')
        CAMERA = 'camera', _('摄像头')
        COMPUTER = 'computer', _('电脑')
        VIDEO_CONF = 'video_conf', _('视频会议系统')
        OTHER = 'other', _('其他')

    name = models.CharField(_('设备名称'), max_length=100)
    code = models.CharField(_('设备编号'), max_length=50, unique=True)
    equipment_type = models.CharField(
        _('设备类型'),
        max_length=20,
        choices=EquipmentType.choices,
        default=EquipmentType.OTHER
    )
    brand = models.CharField(_('品牌'), max_length=100, blank=True, null=True)
    model = models.CharField(_('型号'), max_length=100, blank=True, null=True)
    serial_number = models.CharField(_('序列号'), max_length=100, blank=True, null=True)
    purchase_date = models.DateField(_('购买日期'), blank=True, null=True)
    warranty_expiry = models.DateField(_('保修到期'), blank=True, null=True)
    room = models.ForeignKey(
        MeetingRoom,
        on_delete=models.SET_NULL,
        verbose_name=_('所属房间'),
        related_name='equipment_items',
        blank=True,
        null=True
    )
    status = models.CharField(
        _('状态'),
        max_length=20,
        choices=MeetingRoom.EquipmentStatus.choices,
        default=MeetingRoom.EquipmentStatus.GOOD
    )
    description = models.TextField(_('设备描述'), blank=True, null=True)
    last_maintenance_date = models.DateField(_('上次维护日期'), blank=True, null=True)
    next_maintenance_date = models.DateField(_('下次维护日期'), blank=True, null=True)
    remarks = models.TextField(_('备注'), blank=True, null=True)
    created_at = models.DateTimeField(_('创建时间'), auto_now_add=True)
    updated_at = models.DateTimeField(_('更新时间'), auto_now=True)

    class Meta:
        verbose_name = _('设备管理')
        verbose_name_plural = _('设备管理')
        db_table = 'meeting_equipment'
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"
