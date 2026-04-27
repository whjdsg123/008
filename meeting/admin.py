from django.contrib import admin
from .models import (
    MeetingRoom, BookingRule, Booking, CheckInLog,
    RoomUsageLog, Equipment
)


class EquipmentInline(admin.TabularInline):
    model = Equipment
    extra = 0
    fields = ('code', 'name', 'equipment_type', 'brand', 'status')


@admin.register(MeetingRoom)
class MeetingRoomAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'code', 'room_type', 'floor', 'capacity',
        'min_reserve_level', 'equipment_status', 'is_active', 'requires_approval'
    )
    search_fields = ('name', 'code')
    list_filter = ('room_type', 'equipment_status', 'is_active', 'requires_approval')
    inlines = [EquipmentInline]
    filter_horizontal = ()


@admin.register(BookingRule)
class BookingRuleAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'code', 'room_type', 'min_booking_duration',
        'max_booking_duration', 'max_advance_days', 'start_time', 'end_time', 'is_active'
    )
    search_fields = ('name', 'code')
    list_filter = ('room_type', 'is_active')


class CheckInLogInline(admin.TabularInline):
    model = CheckInLog
    extra = 0
    readonly_fields = ('checkin_type', 'method', 'user', 'ip_address', 'created_at')


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        'booking_no', 'title', 'room', 'organizer',
        'start_time', 'end_time', 'expected_attendees', 'status', 'created_at'
    )
    search_fields = ('booking_no', 'title', 'organizer__username', 'room__name')
    list_filter = ('status', 'room__room_type', 'start_time')
    readonly_fields = (
        'check_in_time', 'check_in_method', 'check_out_time',
        'actual_start_time', 'actual_end_time', 'use_duration'
    )
    inlines = [CheckInLogInline]
    filter_horizontal = ('participants',)
    actions = ['approve_bookings', 'cancel_bookings']
    
    def approve_bookings(self, request, queryset):
        from django.utils import timezone
        for booking in queryset:
            if booking.status == Booking.Status.PENDING_APPROVAL:
                booking.status = Booking.Status.APPROVED
                booking.approval_by = request.user
                booking.approval_time = timezone.now()
                booking.save()
        self.message_user(request, f'已审批通过 {queryset.count()} 条预订')
    approve_bookings.short_description = '审批通过选中的预订'
    
    def cancel_bookings(self, request, queryset):
        from django.utils import timezone
        for booking in queryset:
            if booking.status in [
                Booking.Status.CONFIRMED,
                Booking.Status.APPROVED,
                Booking.Status.PENDING_APPROVAL
            ]:
                booking.status = Booking.Status.CANCELLED
                booking.cancelled_by = request.user
                booking.cancelled_at = timezone.now()
                booking.save()
        self.message_user(request, f'已取消 {queryset.count()} 条预订')
    cancel_bookings.short_description = '取消选中的预订'


@admin.register(RoomUsageLog)
class RoomUsageLogAdmin(admin.ModelAdmin):
    list_display = (
        'room', 'title', 'organizer', 'attendees_count',
        'start_time', 'end_time', 'duration_minutes', 'created_at'
    )
    search_fields = ('title', 'organizer__username', 'room__name')
    list_filter = ('room__room_type', 'start_time')


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'name', 'equipment_type', 'brand', 'model',
        'room', 'status', 'purchase_date', 'created_at'
    )
    search_fields = ('code', 'name', 'brand', 'model', 'serial_number')
    list_filter = ('equipment_type', 'status')
