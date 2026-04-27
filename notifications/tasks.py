from celery import shared_task
from datetime import date, timedelta
from django.utils import timezone
from django.db.models import Q
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings

from crm.models import Contract, Customer, Contact, FollowUp
from meeting.models import Booking
from budget.models import Budget, BudgetPeriod
from notifications.models import Notification, NotificationPreference, TodoTask
from core.models import User


@shared_task
def send_email_notification(notification_id):
    try:
        notification = Notification.objects.get(id=notification_id)
    except Notification.DoesNotExist:
        return False
    
    if notification.channel != Notification.Channel.EMAIL:
        return False
    
    try:
        html_message = render_to_string('emails/notification.html', {
            'notification': notification,
            'user': notification.recipient,
        })
        
        send_mail(
            subject=f"{settings.EMAIL_SUBJECT_PREFIX}{notification.subject}",
            message=notification.content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[notification.recipient.email],
            html_message=html_message,
            fail_silently=False,
        )
        
        notification.status = Notification.Status.SENT
        notification.sent_at = timezone.now()
        notification.save()
        
        return True
        
    except Exception as e:
        notification.status = Notification.Status.FAILED
        notification.error_message = str(e)
        notification.retry_count += 1
        notification.save()
        return False


@shared_task
def create_notification(
    recipient_id,
    subject,
    content,
    notification_type=None,
    channel=Notification.Channel.IN_APP,
    related_object=None,
    priority=Notification.Priority.MEDIUM,
    sender_id=None
):
    try:
        recipient = User.objects.get(id=recipient_id)
    except User.DoesNotExist:
        return None
    
    try:
        pref = NotificationPreference.objects.get(user=recipient)
        if channel == Notification.Channel.EMAIL and not pref.email_enabled:
            return None
        if channel == Notification.Channel.SMS and not pref.sms_enabled:
            return None
    except NotificationPreference.DoesNotExist:
        pass
    
    sender = None
    if sender_id:
        try:
            sender = User.objects.get(id=sender_id)
        except User.DoesNotExist:
            pass
    
    notification = Notification.objects.create(
        recipient=recipient,
        sender=sender,
        subject=subject,
        content=content,
        notification_type=notification_type,
        channel=channel,
        priority=priority,
        status=Notification.Status.PENDING,
    )
    
    if channel == Notification.Channel.EMAIL and recipient.email:
        send_email_notification.delay(notification.id)
    
    return notification.id


@shared_task
def check_contract_expiry():
    today = date.today()
    check_days = [7, 3, 1]
    
    for days in check_days:
        target_date = today + timedelta(days=days)
        
        contracts = Contract.objects.filter(
            status__in=[
                Contract.Status.SIGNED,
                Contract.Status.EXECUTING
            ],
            end_date=target_date
        ).select_related('customer', 'salesperson', 'sales_region')
        
        for contract in contracts:
            notification_title = f'合同即将到期提醒: {contract.name}'
            notification_content = (
                f'合同 {contract.name}（{contract.contract_no}）'
                f'将于 {contract.end_date} 到期，还有 {days} 天。\n'
                f'客户: {contract.customer.name if contract.customer else "N/A"}\n'
                f'金额: {contract.amount}\n'
                f'请及时跟进合同续签事宜。'
            )
            
            recipients = set()
            if contract.salesperson:
                recipients.add(contract.salesperson.id)
            
            if contract.customer and contract.customer.owner:
                recipients.add(contract.customer.owner.id)
            
            sales_directors = User.objects.filter(
                role__code='sales_director',
                is_active=True
            )
            for director in sales_directors:
                recipients.add(director.id)
            
            for recipient_id in recipients:
                create_notification.delay(
                    recipient_id=recipient_id,
                    subject=notification_title,
                    content=notification_content,
                    notification_type='contract_expiry',
                    channel=Notification.Channel.IN_APP,
                    priority=Notification.Priority.HIGH if days <= 3 else Notification.Priority.MEDIUM,
                )
                
                create_notification.delay(
                    recipient_id=recipient_id,
                    subject=notification_title,
                    content=notification_content,
                    notification_type='contract_expiry',
                    channel=Notification.Channel.EMAIL,
                    priority=Notification.Priority.HIGH if days <= 3 else Notification.Priority.MEDIUM,
                )
    
    return f"Checked contracts expiring in {check_days} days"


@shared_task
def check_customer_birthday():
    today = date.today()
    today_month = today.month
    today_day = today.day
    
    contacts = Contact.objects.filter(
        birthday__month=today_month,
        birthday__day=today_day,
        customer__is_active=True
    ).select_related('customer')
    
    for contact in contacts:
        customer = contact.customer
        notification_title = f'生日提醒: {contact.name}'
        notification_content = (
            f'今日是 {contact.name}（{customer.name}）的生日！\n'
            f'联系方式: {contact.mobile or contact.phone or "N/A"}\n'
            f'请及时送上生日祝福，维护客户关系。'
        )
        
        recipients = set()
        if customer.owner:
            recipients.add(customer.owner.id)
        
        if customer.sales_region and customer.sales_region.manager:
            recipients.add(customer.sales_region.manager.id)
        
        for recipient_id in recipients:
            create_notification.delay(
                recipient_id=recipient_id,
                subject=notification_title,
                content=notification_content,
                notification_type='birthday',
                channel=Notification.Channel.IN_APP,
                priority=Notification.Priority.MEDIUM,
            )
            
            create_notification.delay(
                recipient_id=recipient_id,
                subject=notification_title,
                content=notification_content,
                notification_type='birthday',
                channel=Notification.Channel.EMAIL,
                priority=Notification.Priority.MEDIUM,
            )
    
    return f"Checked {contacts.count()} birthdays for today"


@shared_task
def check_followup_tasks():
    now = timezone.now()
    today = now.date()
    
    followups = FollowUp.objects.filter(
        next_followup_date=today
    ).select_related('lead', 'customer', 'created_by')
    
    for followup in followups:
        target = followup.lead or followup.customer
        if not target:
            continue
        
        TodoTask.objects.get_or_create(
            title=f'跟进提醒: {target.name}',
            assignee=followup.created_by,
            task_type=TodoTask.TaskType.FOLLOWUP,
            due_date=today,
            defaults={
                'description': f'计划跟进日期已到，请及时跟进。\n上次跟进内容: {followup.content[:200] if followup.content else ""}',
                'priority': TodoTask.Priority.MEDIUM,
            }
        )
        
        notification_title = f'跟进任务提醒: {target.name}'
        notification_content = (
            f'计划跟进日期已到，请及时跟进 {target.name}。\n'
            f'上次跟进方式: {followup.get_followup_type_display() if followup.followup_type else "N/A"}\n'
            f'上次跟进结果: {followup.get_result_display() if followup.result else "N/A"}'
        )
        
        if followup.created_by:
            create_notification.delay(
                recipient_id=followup.created_by.id,
                subject=notification_title,
                content=notification_content,
                notification_type='followup_task',
                channel=Notification.Channel.IN_APP,
                priority=Notification.Priority.MEDIUM,
            )
    
    return f"Checked {followups.count()} followups for today"


@shared_task
def check_meeting_reminders():
    now = timezone.now()
    reminder_minutes = 30
    reminder_time = now + timezone.timedelta(minutes=reminder_minutes)
    
    bookings = Booking.objects.filter(
        status__in=[
            Booking.Status.CONFIRMED,
            Booking.Status.APPROVED
        ],
        start_time__gte=now,
        start_time__lte=reminder_time,
    ).select_related('room', 'organizer')
    
    for booking in bookings:
        time_until = int((booking.start_time - now).total_seconds() / 60)
        
        notification_title = f'会议提醒: {booking.title}'
        notification_content = (
            f'您的会议 "{booking.title}" 将于 {time_until} 分钟后开始。\n'
            f'会议室: {booking.room.name}\n'
            f'时间: {booking.start_time.strftime("%Y-%m-%d %H:%M")} - {booking.end_time.strftime("%H:%M")}\n'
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
            
            create_notification.delay(
                recipient_id=recipient_id,
                subject=notification_title,
                content=notification_content,
                notification_type='meeting_reminder',
                channel=Notification.Channel.EMAIL,
                priority=Notification.Priority.MEDIUM,
            )
    
    return f"Sent reminders for {bookings.count()} upcoming meetings"


@shared_task
def check_budget_alerts():
    active_period = BudgetPeriod.objects.filter(is_active=True).first()
    if not active_period:
        return "No active budget period"
    
    budgets = Budget.objects.filter(
        period=active_period,
        status=Budget.Status.APPROVED
    ).select_related('sales_region')
    
    for budget in budgets:
        total_budget = budget.total_amount
        if total_budget <= 0:
            continue
        
        usage_percent = (budget.used_amount / total_budget * 100)
        
        if usage_percent >= 90:
            priority = Notification.Priority.HIGH
            alert_type = 'critical'
        elif usage_percent >= 80:
            priority = Notification.Priority.MEDIUM
            alert_type = 'warning'
        else:
            continue
        
        notification_title = f'预算使用预警: {budget.name}'
        notification_content = (
            f'预算 "{budget.name}" 已使用 {usage_percent:.1f}%。\n'
            f'销售区域: {budget.sales_region.name if budget.sales_region else "N/A"}\n'
            f'总预算: {total_budget}\n'
            f'已使用: {budget.used_amount}\n'
            f'已冻结: {budget.frozen_amount}\n'
            f'剩余可用: {budget.remaining_amount}\n'
            f'请注意控制支出，避免预算超支。'
        )
        
        recipients = set()
        if budget.sales_region and budget.sales_region.manager:
            recipients.add(budget.sales_region.manager.id)
        
        finance_users = User.objects.filter(
            role__code='finance',
            is_active=True
        )
        for user in finance_users:
            recipients.add(user.id)
        
        sales_directors = User.objects.filter(
            role__code='sales_director',
            is_active=True
        )
        for director in sales_directors:
            recipients.add(director.id)
        
        for recipient_id in recipients:
            create_notification.delay(
                recipient_id=recipient_id,
                subject=notification_title,
                content=notification_content,
                notification_type='budget_alert',
                channel=Notification.Channel.IN_APP,
                priority=priority,
            )
            
            create_notification.delay(
                recipient_id=recipient_id,
                subject=notification_title,
                content=notification_content,
                notification_type='budget_alert',
                channel=Notification.Channel.EMAIL,
                priority=priority,
            )
    
    return f"Checked {budgets.count()} budgets for alerts"


@shared_task
def send_scheduled_notifications():
    now = timezone.now()
    
    notifications = Notification.objects.filter(
        status=Notification.Status.PENDING,
        scheduled_at__lte=now,
    )
    
    sent_count = 0
    for notification in notifications:
        if notification.channel == Notification.Channel.EMAIL:
            result = send_email_notification(notification.id)
            if result:
                sent_count += 1
        else:
            notification.status = Notification.Status.SENT
            notification.sent_at = now
            notification.save()
            sent_count += 1
    
    return f"Sent {sent_count} scheduled notifications"
