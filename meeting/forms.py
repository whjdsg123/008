from django import forms
from .models import Booking, MeetingRoom


class BookingForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = [
            'room', 'title', 'description', 'participants',
            'external_participants', 'expected_attendees',
            'start_time', 'end_time', 'requires_equipment',
            'attachments', 'remarks'
        ]
        widgets = {
            'start_time': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'end_time': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['room'].queryset = MeetingRoom.objects.filter(is_active=True)
    
    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        room = cleaned_data.get('room')
        
        if start_time and end_time:
            if end_time <= start_time:
                raise forms.ValidationError('结束时间必须晚于开始时间')
        
        if room and start_time and end_time:
            overlapping_bookings = Booking.objects.filter(
                room=room,
                status__in=[
                    Booking.Status.CONFIRMED,
                    Booking.Status.APPROVED,
                    Booking.Status.CHECKED_IN
                ],
                start_time__lt=end_time,
                end_time__gt=start_time
            )
            
            if self.instance and self.instance.pk:
                overlapping_bookings = overlapping_bookings.exclude(pk=self.instance.pk)
            
            if overlapping_bookings.exists():
                raise forms.ValidationError('该时段会议室已被预订')
        
        return cleaned_data
