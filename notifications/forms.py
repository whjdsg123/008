from django import forms
from .models import TodoTask, NotificationPreference


class TodoTaskForm(forms.ModelForm):
    class Meta:
        model = TodoTask
        fields = [
            'title', 'task_type', 'description', 'priority',
            'due_date', 'due_time', 'reminder_at', 'tags',
            'parent_task', 'remarks'
        ]
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'due_time': forms.TimeInput(attrs={'type': 'time'}),
            'reminder_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }


class NotificationPreferenceForm(forms.ModelForm):
    class Meta:
        model = NotificationPreference
        fields = [
            'email_enabled', 'sms_enabled', 'wechat_enabled', 'in_app_enabled',
            'birthday_reminder', 'birthday_reminder_days',
            'contract_expiry_reminder',
            'followup_reminder', 'followup_reminder_hours',
            'meeting_reminder', 'meeting_reminder_minutes',
            'approval_reminder', 'budget_alert', 'budget_alert_threshold',
            'enable_quiet_hours', 'quiet_start_time', 'quiet_end_time'
        ]
