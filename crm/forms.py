from django import forms
from django.db import models
from .models import (
    Lead, Customer, Contact, FollowUp, Contract, ServiceTicket
)


class LeadImportForm(forms.Form):
    file = forms.FileField(
        label='选择文件',
        help_text='支持 .xlsx, .xls, .csv 格式文件',
        widget=forms.ClearableFileInput(attrs={
            'class': 'form-control',
            'accept': '.xlsx,.xls,.csv'
        })
    )
    update_existing = forms.BooleanField(
        label='更新已存在的记录',
        help_text='如果找到同名且电话/手机号匹配的记录，是否更新？',
        required=False,
        initial=True
    )
    
    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            ext = file.name.split('.')[-1].lower()
            if ext not in ['xlsx', 'xls', 'csv']:
                raise forms.ValidationError('不支持的文件格式，请上传 .xlsx, .xls, 或 .csv 文件')
        return file


class LeadForm(forms.ModelForm):
    class Meta:
        model = Lead
        fields = [
            'name', 'contact_person', 'phone', 'mobile', 'email',
            'address', 'source', 'industry', 'sales_region', 'assigned_to',
            'status', 'priority', 'estimated_budget', 'next_followup_date',
            'description', 'remarks', 'is_public'
        ]
        widgets = {
            'next_followup_date': forms.DateInput(attrs={'type': 'date'}),
        }


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = [
            'name', 'customer_type', 'credit_rating', 'contact_person',
            'phone', 'mobile', 'email', 'website', 'address',
            'industry', 'sales_region', 'owner',
            'business_license', 'legal_representative',
            'registered_capital', 'established_date',
            'annual_revenue', 'employee_count',
            'description', 'remarks', 'is_vip'
        ]
        widgets = {
            'established_date': forms.DateInput(attrs={'type': 'date'}),
        }


class ContactForm(forms.ModelForm):
    class Meta:
        model = Contact
        fields = [
            'customer', 'name', 'gender', 'position', 'department',
            'phone', 'mobile', 'email', 'wechat', 'qq', 'birthday',
            'address', 'is_primary', 'is_decision_maker', 'remarks'
        ]
        widgets = {
            'birthday': forms.DateInput(attrs={'type': 'date'}),
        }


class FollowUpForm(forms.ModelForm):
    class Meta:
        model = FollowUp
        fields = [
            'lead', 'customer', 'followup_type', 'contact_person',
            'followup_date', 'next_followup_date', 'content', 'result',
            'duration_minutes', 'attachments', 'remarks'
        ]
        widgets = {
            'followup_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'next_followup_date': forms.DateInput(attrs={'type': 'date'}),
        }


class ContractForm(forms.ModelForm):
    class Meta:
        model = Contract
        fields = [
            'customer', 'name', 'contract_type', 'amount',
            'start_date', 'end_date', 'sign_date',
            'contact_person', 'contact_phone', 'content',
            'terms', 'attachments', 'remarks'
        ]
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'sign_date': forms.DateInput(attrs={'type': 'date'}),
        }


class ServiceTicketForm(forms.ModelForm):
    class Meta:
        model = ServiceTicket
        fields = [
            'customer', 'contract', 'title', 'service_type',
            'priority', 'contact_person', 'contact_phone',
            'description', 'response_deadline', 'resolve_deadline',
            'attachments', 'remarks'
        ]
        widgets = {
            'response_deadline': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'resolve_deadline': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }
