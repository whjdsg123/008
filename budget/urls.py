from django.urls import path
from . import views

app_name = 'budget'

urlpatterns = [
    path('', views.budget_list, name='budget_list'),
    path('<int:pk>/', views.budget_detail, name='budget_detail'),
    path('create/', views.budget_create, name='budget_create'),
    
    path('claims/', views.claim_list, name='claim_list'),
    path('claims/<int:pk>/', views.claim_detail, name='claim_detail'),
    path('claims/create/', views.claim_create, name='claim_create'),
    path('claims/<int:pk>/submit/', views.claim_submit, name='claim_submit'),
    
    path('periods/', views.period_list, name='period_list'),
    path('categories/', views.category_list, name='category_list'),
]
