from celery import shared_task
from django.utils import timezone
from meeting.models import Booking
from meeting.qr_service import CheckInService


@shared_task
def auto_checkout_meetings():
    results = CheckInService.auto_checkout_expired_bookings()
    
    successful = sum(1 for r in results if r.get('success', False))
    failed = len(results) - successful
    
    return f"Auto checked out {successful} meetings, {failed} failed"


@shared_task
def send_meeting_reminder(booking_id, minutes_before=30):
    try:
        from meeting.models import Booking
        from notifications.tasks import create_notification
        from notifications.models import Notification
        
        booking = Booking.objects.get(id=booking_id)
        
        notification_title = f'会议提醒: {booking.title}'
        notification_content = (
            f'您的会议 "{booking.title}" 将于 {minutes_before} 分钟后开始。\n'
            f'会议室: {booking.room.name}\n'
            f'请准时参加，或提前扫码签到。'
        )
        
        recipients = set()
        if booking.organizer:
            recipients.add(booking.organizer.id)
        
        for participant in booking.participants.all():
            recipients.add(participant.id)
        
        for recipient_id in recipients:
            create_notification.delay(
                recipient_id=recipient_id,
                subject=notification_title,
                content=notification_content,
                notification_type='meeting_reminder',
                channel=Notification.Channel.IN_APP,
                priority=Notification.Priority.MEDIUM,
            )
        
        return f"Sent reminder for booking {booking_id}"
        
    except Booking.DoesNotExist:
        return f"Booking {booking_id} not found"
