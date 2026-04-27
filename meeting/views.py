from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from datetime import datetime, timedelta
from .models import MeetingRoom, Booking, BookingRule
from .forms import BookingForm
from .qr_service import (
    QRCodeService,
    MeetingRoomQRService,
    BookingQRService,
    CheckInService,
)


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
    
    qr_available = QRCodeService.is_available()
    qr_data = None
    if qr_available:
        qr_data = MeetingRoomQRService.generate_room_qr_base64(room)
    
    current_bookings = CheckInService.get_current_bookings_for_room(room)
    
    context = {
        'room': room,
        'upcoming_bookings': upcoming_bookings,
        'can_reserve': can_reserve,
        'qr_available': qr_available,
        'qr_data': qr_data,
        'current_bookings': current_bookings,
    }
    return render(request, 'meeting/room_detail.html', context)


@login_required
def room_qrcode(request, pk):
    room = get_object_or_404(MeetingRoom, pk=pk)
    
    if not QRCodeService.is_available():
        messages.error(request, '请安装 qrcode 库以支持二维码生成')
        return redirect('meeting:room_detail', pk=pk)
    
    try:
        buffer = MeetingRoomQRService.generate_room_qr_code(room)
        response = render(request, 'meeting/qrcode_display.html', {
            'room': room,
            'title': f'会议室: {room.name}',
            'subtitle': f'扫码签到 - {room.code}',
        })
        return response
    except Exception as e:
        messages.error(request, f'二维码生成失败: {str(e)}')
        return redirect('meeting:room_detail', pk=pk)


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
    
    qr_available = QRCodeService.is_available()
    qr_data = None
    if qr_available and booking.status in [
        Booking.Status.CONFIRMED,
        Booking.Status.APPROVED,
        Booking.Status.CHECKED_IN
    ]:
        qr_data = BookingQRService.generate_booking_qr_base64(booking)
    
    checkin_validation = CheckInService.validate_booking_for_checkin(booking, request.user)
    
    context = {
        'booking': booking,
        'qr_available': qr_available,
        'qr_data': qr_data,
        'checkin_validation': checkin_validation,
    }
    return render(request, 'meeting/booking_detail.html', context)


@login_required
def booking_qrcode(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    
    if booking.status not in [
        Booking.Status.CONFIRMED,
        Booking.Status.APPROVED,
        Booking.Status.CHECKED_IN
    ]:
        messages.error(request, '只有已确认的预订才能生成签到二维码')
        return redirect('meeting:booking_detail', pk=pk)
    
    if not QRCodeService.is_available():
        messages.error(request, '请安装 qrcode 库以支持二维码生成')
        return redirect('meeting:booking_detail', pk=pk)
    
    context = {
        'booking': booking,
        'title': f'预订签到: {booking.title}',
        'subtitle': f'{booking.room.name} - {booking.start_time.strftime("%Y-%m-%d %H:%M")}',
    }
    return render(request, 'meeting/qrcode_display.html', context)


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
    
    result = CheckInService.checkin(booking, request.user, 'manual')
    
    if result.get('success'):
        messages.success(request, result['message'])
    else:
        messages.error(request, result['message'])
    
    return redirect('meeting:booking_detail', pk=pk)


@login_required
def booking_checkout(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    
    result = CheckInService.checkout(booking, request.user, 'manual')
    
    if result.get('success'):
        messages.success(request, result['message'])
        if result.get('duration_minutes'):
            messages.info(request, f'实际使用时长: {result["duration_minutes"]} 分钟')
    else:
        messages.error(request, result['message'])
    
    return redirect('meeting:booking_detail', pk=pk)


@login_required
def scan_qrcode(request):
    if request.method == 'POST':
        qr_data = request.POST.get('qr_data', '').strip()
        
        if not qr_data:
            messages.error(request, '请输入二维码内容')
            return redirect('meeting:scan_qrcode')
        
        result = CheckInService.scan_and_checkin(
            qr_data, 
            request.user,
            ip_address=request.META.get('REMOTE_ADDR'),
            device_info={'user_agent': request.META.get('HTTP_USER_AGENT', '')}
        )
        
        if result.get('success'):
            messages.success(request, result['message'])
            if result.get('booking'):
                return redirect('meeting:booking_detail', pk=result['booking'].id)
        else:
            messages.error(request, result['message'])
    
    context = {}
    return render(request, 'meeting/scan_qrcode.html', context)


@login_required
@require_POST
def api_scan_qrcode(request):
    qr_data = request.POST.get('qr_data', '').strip()
    
    if not qr_data:
        return JsonResponse({
            'success': False,
            'message': '请输入二维码内容'
        }, status=400)
    
    result = CheckInService.scan_and_checkin(
        qr_data,
        request.user,
        ip_address=request.META.get('REMOTE_ADDR'),
        device_info={'user_agent': request.META.get('HTTP_USER_AGENT', '')}
    )
    
    if result.get('success'):
        response_data = {
            'success': True,
            'message': result['message'],
        }
        if result.get('booking'):
            response_data['booking'] = {
                'id': result['booking'].id,
                'title': result['booking'].title,
                'room_name': result['booking'].room.name,
                'start_time': result['booking'].start_time.isoformat(),
                'end_time': result['booking'].end_time.isoformat(),
            }
        if result.get('checkin_log'):
            response_data['checkin_time'] = result.get('checkin_time').isoformat() if result.get('checkin_time') else None
        return JsonResponse(response_data)
    else:
        return JsonResponse({
            'success': False,
            'message': result['message'],
            'errors': result.get('errors', []),
            'warnings': result.get('warnings', []),
        }, status=400)


@login_required
def booking_calendar(request):
    today = timezone.now().date()
    rooms = MeetingRoom.objects.filter(is_active=True)
    
    context = {
        'rooms': rooms,
        'today': today,
    }
    return render(request, 'meeting/booking_calendar.html', context)
