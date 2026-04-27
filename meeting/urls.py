from django.urls import path
from . import views

app_name = 'meeting'

urlpatterns = [
    path('', views.room_list, name='room_list'),
    path('<int:pk>/', views.room_detail, name='room_detail'),
    path('<int:pk>/qrcode/', views.room_qrcode, name='room_qrcode'),
    
    path('bookings/', views.booking_list, name='booking_list'),
    path('bookings/<int:pk>/', views.booking_detail, name='booking_detail'),
    path('bookings/create/', views.booking_create, name='booking_create'),
    path('bookings/<int:pk>/cancel/', views.booking_cancel, name='booking_cancel'),
    path('bookings/<int:pk>/checkin/', views.booking_checkin, name='booking_checkin'),
    path('bookings/<int:pk>/checkout/', views.booking_checkout, name='booking_checkout'),
    path('bookings/<int:pk>/qrcode/', views.booking_qrcode, name='booking_qrcode'),
    
    path('scan/', views.scan_qrcode, name='scan_qrcode'),
    path('api/scan/', views.api_scan_qrcode, name='api_scan_qrcode'),
    
    path('calendar/', views.booking_calendar, name='booking_calendar'),
]
