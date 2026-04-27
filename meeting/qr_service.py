import io
import base64
from datetime import datetime
from django.utils import timezone
from django.urls import reverse
from django.conf import settings
from meeting.models import MeetingRoom, Booking, CheckInLog

try:
    import qrcode
    from qrcode.image.pil import PilImage
    QRCODE_AVAILABLE = True
except ImportError:
    QRCODE_AVAILABLE = False


class QRCodeService:
    
    @staticmethod
    def is_available():
        return QRCODE_AVAILABLE
    
    @staticmethod
    def generate_qr_code(data, size=10, border=4, error_correction='M'):
        if not QRCODE_AVAILABLE:
            raise ImportError('请安装 qrcode 库以支持二维码生成')
        
        error_correction_map = {
            'L': qrcode.constants.ERROR_CORRECT_L,
            'M': qrcode.constants.ERROR_CORRECT_M,
            'Q': qrcode.constants.ERROR_CORRECT_Q,
            'H': qrcode.constants.ERROR_CORRECT_H,
        }
        
        qr = qrcode.QRCode(
            version=None,
            error_correction=error_correction_map.get(error_correction, qrcode.constants.ERROR_CORRECT_M),
            box_size=size,
            border=border,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        return buffer
    
    @staticmethod
    def generate_qr_code_base64(data, size=10, border=4):
        buffer = QRCodeService.generate_qr_code(data, size, border)
        base64_data = base64.b64encode(buffer.getvalue()).decode()
        return f"data:image/png;base64,{base64_data}"


class MeetingRoomQRService:
    
    @staticmethod
    def get_room_qr_data(room):
        return f"meetingroom:{room.id}:{room.code}"
    
    @staticmethod
    def generate_room_qr_code(room):
        data = MeetingRoomQRService.get_room_qr_data(room)
        return QRCodeService.generate_qr_code(data)
    
    @staticmethod
    def generate_room_qr_base64(room):
        data = MeetingRoomQRService.get_room_qr_data(room)
        return QRCodeService.generate_qr_code_base64(data)
    
    @staticmethod
    def parse_room_qr_data(data):
        if data.startswith('meetingroom:'):
            parts = data.split(':')
            if len(parts) >= 2:
                try:
                    room_id = int(parts[1])
                    return {
                        'type': 'meeting_room',
                        'room_id': room_id,
                        'room_code': parts[2] if len(parts) > 2 else None
                    }
                except ValueError:
                    pass
        return None


class BookingQRService:
    
    @staticmethod
    def get_booking_qr_data(booking):
        timestamp = int(booking.start_time.timestamp()) if booking.start_time else 0
        return f"booking:{booking.id}:{booking.booking_no}:{timestamp}"
    
    @staticmethod
    def generate_booking_qr_code(booking):
        data = BookingQRService.get_booking_qr_data(booking)
        return QRCodeService.generate_qr_code(data, size=8)
    
    @staticmethod
    def generate_booking_qr_base64(booking):
        data = BookingQRService.get_booking_qr_data(booking)
        return QRCodeService.generate_qr_code_base64(data, size=8)
    
    @staticmethod
    def parse_booking_qr_data(data):
        if data.startswith('booking:'):
            parts = data.split(':')
            if len(parts) >= 3:
                try:
                    booking_id = int(parts[1])
                    return {
                        'type': 'booking',
                        'booking_id': booking_id,
                        'booking_no': parts[2] if len(parts) > 2 else None
                    }
                except ValueError:
                    pass
        return None


class CheckInService:
    
    @staticmethod
    def validate_booking_for_checkin(booking, user):
        errors = []
        warnings = []
        
        if booking.status not in [
            Booking.Status.CONFIRMED,
            Booking.Status.APPROVED,
            Booking.Status.CHECKED_IN
        ]:
            errors.append(f'预订状态为 {booking.get_status_display()}，无法签到')
        
        now = timezone.now()
        
        checkin_window_start = booking.start_time - timezone.timedelta(minutes=30)
        checkin_window_end = booking.end_time
        
        if now < checkin_window_start:
            minutes_early = int((checkin_window_start - now).total_seconds() / 60)
            warnings.append(f'提前 {minutes_early} 分钟签到，提前30分钟内可签到')
        
        if now > checkin_window_end:
            errors.append('预订已结束，无法签到')
        
        if booking.organizer != user and not user.is_superuser:
            if user not in booking.participants.all():
                warnings.append('您不是此预订的组织者或参与者')
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'can_checkin': booking.status in [Booking.Status.CONFIRMED, Booking.Status.APPROVED],
            'can_checkout': booking.status == Booking.Status.CHECKED_IN
        }
    
    @staticmethod
    def checkin_by_room_code(room_code, user, checkin_method='qrcode'):
        try:
            room = MeetingRoom.objects.get(code=room_code)
        except MeetingRoom.DoesNotExist:
            return {
                'success': False,
                'message': '会议室不存在'
            }
        
        now = timezone.now()
        
        bookings = Booking.objects.filter(
            room=room,
            status__in=[Booking.Status.CONFIRMED, Booking.Status.APPROVED, Booking.Status.CHECKED_IN],
            start_time__lte=now + timezone.timedelta(minutes=30),
            end_time__gte=now
        ).order_by('start_time')
        
        if not bookings.exists():
            return {
                'success': False,
                'message': '当前会议室没有进行中的预订'
            }
        
        booking = bookings.first()
        
        return CheckInService.checkin(booking, user, checkin_method)
    
    @staticmethod
    def checkin(booking, user, checkin_method='manual'):
        validation = CheckInService.validate_booking_for_checkin(booking, user)
        
        if not validation['valid']:
            return {
                'success': False,
                'message': '; '.join(validation['errors']),
                'errors': validation['errors'],
                'warnings': validation['warnings']
            }
        
        if not validation['can_checkin']:
            if booking.status == Booking.Status.CHECKED_IN:
                return {
                    'success': False,
                    'message': '已经签到过了',
                    'already_checked_in': True,
                    'warnings': validation['warnings']
                }
            return {
                'success': False,
                'message': '当前状态无法签到',
                'warnings': validation['warnings']
            }
        
        now = timezone.now()
        
        booking.status = Booking.Status.CHECKED_IN
        booking.check_in_time = now
        booking.check_in_method = checkin_method
        booking.actual_start_time = now
        booking.save(update_fields=[
            'status', 'check_in_time', 'check_in_method',
            'actual_start_time', 'updated_at'
        ])
        
        checkin_log = CheckInLog.objects.create(
            booking=booking,
            user=user,
            checkin_type='checkin',
            method=checkin_method,
        )
        
        return {
            'success': True,
            'message': '签到成功',
            'booking': booking,
            'checkin_log': checkin_log,
            'checkin_time': now,
            'warnings': validation['warnings']
        }
    
    @staticmethod
    def checkout(booking, user, checkin_method='manual'):
        if booking.status != Booking.Status.CHECKED_IN:
            return {
                'success': False,
                'message': '预订不在签到状态，无法签退'
            }
        
        now = timezone.now()
        
        duration_minutes = 0
        if booking.actual_start_time:
            duration_minutes = int((now - booking.actual_start_time).total_seconds() / 60)
        
        booking.status = Booking.Status.COMPLETED
        booking.check_out_time = now
        booking.actual_end_time = now
        booking.use_duration = duration_minutes
        booking.save(update_fields=[
            'status', 'check_out_time', 'actual_end_time',
            'use_duration', 'updated_at'
        ])
        
        checkout_log = CheckInLog.objects.create(
            booking=booking,
            user=user,
            checkin_type='checkout',
            method=checkin_method,
        )
        
        return {
            'success': True,
            'message': '签退成功',
            'booking': booking,
            'checkout_log': checkout_log,
            'checkout_time': now,
            'duration_minutes': duration_minutes
        }
    
    @staticmethod
    def scan_and_checkin(qr_data, user, ip_address=None, device_info=None):
        parsed = BookingQRService.parse_booking_qr_data(qr_data)
        
        if parsed:
            try:
                booking = Booking.objects.get(id=parsed['booking_id'])
            except Booking.DoesNotExist:
                return {
                    'success': False,
                    'message': '预订不存在'
                }
            return CheckInService.checkin(booking, user, 'qrcode')
        
        parsed_room = MeetingRoomQRService.parse_room_qr_data(qr_data)
        if parsed_room:
            try:
                room = MeetingRoom.objects.get(id=parsed_room['room_id'])
            except MeetingRoom.DoesNotExist:
                return {
                    'success': False,
                    'message': '会议室不存在'
                }
            return CheckInService.checkin_by_room_code(room.code, user, 'qrcode')
        
        return {
            'success': False,
            'message': '无效的二维码'
        }
    
    @staticmethod
    def get_current_bookings_for_room(room):
        now = timezone.now()
        return Booking.objects.filter(
            room=room,
            status__in=[
                Booking.Status.CONFIRMED,
                Booking.Status.APPROVED,
                Booking.Status.CHECKED_IN
            ],
            start_time__lte=now + timezone.timedelta(minutes=30),
            end_time__gte=now
        ).order_by('start_time')
    
    @staticmethod
    def get_upcoming_bookings_for_user(user, minutes_ahead=30):
        now = timezone.now()
        future_end = now + timezone.timedelta(minutes=minutes_ahead)
        
        return Booking.objects.filter(
            models.Q(organizer=user) | models.Q(participants=user),
            status__in=[Booking.Status.CONFIRMED, Booking.Status.APPROVED],
            start_time__lte=future_end,
            start_time__gte=now
        ).distinct().order_by('start_time')
    
    @staticmethod
    def auto_checkout_expired_bookings():
        now = timezone.now()
        
        expired_bookings = Booking.objects.filter(
            status=Booking.Status.CHECKED_IN,
            end_time__lt=now
        )
        
        results = []
        for booking in expired_bookings:
            result = CheckInService.checkout(booking, None, 'system')
            results.append(result)
        
        return results
