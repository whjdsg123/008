from django.urls import path
from . import views

app_name = 'crm'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    
    path('leads/', views.lead_list, name='lead_list'),
    path('leads/<int:pk>/', views.lead_detail, name='lead_detail'),
    path('leads/create/', views.lead_create, name='lead_create'),
    path('leads/<int:pk>/convert/', views.lead_convert, name='lead_convert'),
    path('leads/import/', views.lead_import, name='lead_import'),
    
    path('customers/', views.customer_list, name='customer_list'),
    path('customers/<int:pk>/', views.customer_detail, name='customer_detail'),
    path('customers/create/', views.customer_create, name='customer_create'),
    
    path('followups/', views.followup_list, name='followup_list'),
    path('followups/create/', views.followup_create, name='followup_create'),
    
    path('contracts/', views.contract_list, name='contract_list'),
    path('contracts/<int:pk>/', views.contract_detail, name='contract_detail'),
    path('contracts/create/', views.contract_create, name='contract_create'),
    
    path('services/', views.service_list, name='service_list'),
    path('services/<int:pk>/', views.service_detail, name='service_detail'),
    path('services/create/', views.service_create, name='service_create'),
    
    path('sources/', views.source_list, name='source_list'),
    path('industries/', views.industry_list, name='industry_list'),
]
