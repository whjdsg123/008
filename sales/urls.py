from django.urls import path
from . import views

app_name = 'sales'

urlpatterns = [
    path('', views.achievement_list, name='achievement_list'),
    path('<int:pk>/', views.achievement_detail, name='achievement_detail'),
    path('create/', views.achievement_create, name='achievement_create'),
    path('<int:pk>/submit/', views.achievement_submit, name='achievement_submit'),
    
    path('products/', views.product_list, name='product_list'),
    path('commissions/', views.commission_list, name='commission_list'),
]
