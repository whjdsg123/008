import os
from celery import Celery
from celery.schedules import crontab
from django.conf import settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'crm_system.settings')

app = Celery('crm_system')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

app.conf.beat_schedule = {
    'check-contract-expiry-daily': {
        'task': 'notifications.tasks.check_contract_expiry',
        'schedule': crontab(hour=9, minute=0),
    },
    'check-customer-birthday-daily': {
        'task': 'notifications.tasks.check_customer_birthday',
        'schedule': crontab(hour=8, minute=30),
    },
    'check-followup-tasks-hourly': {
        'task': 'notifications.tasks.check_followup_tasks',
        'schedule': crontab(minute=0),
    },
    'check-meeting-reminders-15min': {
        'task': 'notifications.tasks.check_meeting_reminders',
        'schedule': crontab(minute='*/15'),
    },
    'check-budget-alerts-daily': {
        'task': 'notifications.tasks.check_budget_alerts',
        'schedule': crontab(hour=10, minute=0),
    },
    'auto-checkout-meetings-hourly': {
        'task': 'meeting.tasks.auto_checkout_meetings',
        'schedule': crontab(minute=0),
    },
    'send-scheduled-notifications-5min': {
        'task': 'notifications.tasks.send_scheduled_notifications',
        'schedule': crontab(minute='*/5'),
    },
}

app.conf.timezone = settings.TIME_ZONE
