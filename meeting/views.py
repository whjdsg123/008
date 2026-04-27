from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from datetime import datetime, timedelta
from .models import MeetingRoom, Booking, BookingRule
from .forms import BookingForm


@login_required
def room_list(request):
    rooms = MeetingRoom.objects.select_related('sales_region').all()
    context = {
        'rooms': rooms,
    }
    return render(request, 'meeting/room_list.html', context)


@login_required
def room_detail(request, pk):
    room = get_object_or_404(MeetingRoom, pk=pk)
    upcoming_bookings = Booking.objects.filter(
        room=room,
        status__in=[
            Booking.Status.CONFIRMED,
            Booking.Status.APPROVED,
            Booking.Status.CHECKED_IN
        ],
        end_time__gt=timezone.now()
    ).order_by('start_time')
    
    can_reserve = room.can_reserve(request.user)
    
    context = {
        'room': room,
        'upcoming_bookings': upcoming_bookings,
        'can_reserve': can_reserve,
    }
    return render(request, 'meeting/room_detail.html', context)


@login_required
def booking_list(request):
    bookings = Booking.objects.select_related(
        'room', 'organizer'
    ).filter(organizer=request.user).order_by('-start_time')
    
    context = {
        'bookings': bookings,
    }
    return render(request, 'meeting/booking_list.html', context)


@login_required
def booking_detail(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    context = {
        'booking': booking,
    }
    return render(request, 'meeting/booking_detail.html', context)


@login_required
def booking_create(request):
    room_id = request.GET.get('room')
    room = None
    
    if room_id:
        room = get_object_or_404(MeetingRoom, pk=room_id)
        if not room.can_reserve(request.user):
            messages.error(request, f'您的职级不足以预约{room.name}')
            return redirect('meeting:room_detail', pk=room_id)
    
    if request.method == 'POST':
        form = BookingForm(request.POST)
        if form.is_valid():
            booking = form.save(commit=False)
            booking.organizer = request.user
            
            if booking.room and booking.room.requires_approval:
                booking.status = Booking.Status.PENDING_APPROVAL
            else:
                booking.status = Booking.Status.CONFIRMED
            
            booking.save()
            
            if booking.participants:
                participants = form.cleaned_data.get('participants', [])
                booking.participants.set(participants)
            
            messages.success(request, '会议室预约成功')
            return redirect('meeting:booking_detail', pk=booking.pk)
    else:
        initial_data = {}
        if room:
            initial_data['room'] = room
        form = BookingForm(initial=initial_data)
    
    context = {
        'form': form,
        'room': room,
    }
    return render(request, 'meeting/booking_form.html', context)


@login_required
def booking_cancel(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    
    if booking.organizer != request.user and not request.user.is_superuser:
        messages.error(request, '您没有权限取消此预订')
        return redirect('meeting:booking_detail', pk=pk)
    
    if booking.status not in [
        Booking.Status.CONFIRMED,
        Booking.Status.APPROVED,
        Booking.Status.PENDING_APPROVAL
    ]:
        messages.error(request, '当前状态不能取消预订')
        return redirect('meeting:booking_detail', pk=pk)
    
    booking.status = Booking.Status.CANCELLED
    booking.cancelled_by = request.user
    booking.cancelled_at = timezone.now()
    booking.save()
    
    messages.success(request, '预订已取消')
    return redirect('meeting:booking_list')


@login_required
def booking_checkin(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    
    if booking.status not in [Booking.Status.CONFIRMED, Booking.Status.APPROVED]:
        messages.error(request, '当前状态不能签到')
        return redirect('meeting:booking_detail', pk=pk)
    
    now = timezone.now()
    booking.status = Booking.Status.CHECKED_IN
    booking.check_in_time = now
    booking.check_in_method = 'manual'
    booking.actual_start_time = now
    booking.save()
    
    messages.success(request, '签到成功')
    return redirect('meeting:booking_detail', pk=pk)


@login_required
def booking_checkout(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    
    if booking.status != Booking.Status.CHECKED_IN:
        messages.error(request, '当前状态不能签退')
        return redirect('meeting:booking_detail', pk=pk)
    
    now = timezone.now()
    booking.status = Booking.Status.COMPLETED
    booking.check_out_time = now
    booking.actual_end_time = now
    
    if booking.actual_start_time:
        booking.use_duration = int((now - booking.actual_start_time).total_seconds() / 60)
    
    booking.save()
    
    messages.success(request, '签退成功，已记录使用时长')
    return redirect('meeting:booking_detail', pk=pk)


@login_required
def booking_calendar(request):
    today = timezone.now().date()
    rooms = MeetingRoom.objects.filter(is_active=True)
    
    context = {
        'rooms': rooms,
        'today': today,
    }
    return render(request, 'meeting/booking_calendar.html', context)
