from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q, Count, Sum
from django.http import HttpResponse
from datetime import date, timedelta
import io
from .models import (
    Lead, Customer, Contact, FollowUp, Contract, ServiceTicket,
    Source, Industry
)
from .forms import (
    LeadForm, LeadImportForm, CustomerForm, ContactForm, FollowUpForm,
    ContractForm, ServiceTicketForm
)
from .import_utils import LeadImporter


@login_required
def dashboard(request):
    today = date.today()
    
    leads_count = Lead.objects.count()
    new_leads = Lead.objects.filter(
        created_at__date=today,
        status=Lead.Status.NEW
    ).count()
    
    customers_count = Customer.objects.count()
    
    contracts_amount = Contract.objects.filter(
        status__in=[
            Contract.Status.SIGNED,
            Contract.Status.EXECUTING,
            Contract.Status.COMPLETED
        ]
    ).aggregate(total=Sum('amount'))['total'] or 0
    
    pending_contracts = Contract.objects.filter(
        status__in=[
            Contract.Status.PENDING_REVIEW,
            Contract.Status.REVIEWING
        ]
    ).count()
    
    pending_services = ServiceTicket.objects.filter(
        status__in=[
            ServiceTicket.Status.OPEN,
            ServiceTicket.Status.ASSIGNED,
            ServiceTicket.Status.PROCESSING
        ]
    ).count()
    
    upcoming_followups = FollowUp.objects.filter(
        next_followup_date__lte=today + timedelta(days=7),
        next_followup_date__gte=today
    ).select_related('lead', 'customer').order_by('next_followup_date')[:5]
    
    expiring_contracts = Contract.objects.filter(
        status__in=[
            Contract.Status.SIGNED,
            Contract.Status.EXECUTING
        ],
        end_date__lte=today + timedelta(days=30),
        end_date__gte=today
    ).select_related('customer').order_by('end_date')[:5]
    
    context = {
        'leads_count': leads_count,
        'new_leads': new_leads,
        'customers_count': customers_count,
        'contracts_amount': contracts_amount,
        'pending_contracts': pending_contracts,
        'pending_services': pending_services,
        'upcoming_followups': upcoming_followups,
        'expiring_contracts': expiring_contracts,
    }
    return render(request, 'crm/dashboard.html', context)


@login_required
def lead_list(request):
    status_filter = request.GET.get('status', '')
    search_query = request.GET.get('q', '')
    
    leads = Lead.objects.select_related(
        'source', 'industry', 'sales_region', 'assigned_to'
    )
    
    if status_filter:
        leads = leads.filter(status=status_filter)
    
    if search_query:
        leads = leads.filter(
            Q(name__icontains=search_query) |
            Q(contact_person__icontains=search_query) |
            Q(phone__icontains=search_query) |
            Q(mobile__icontains=search_query) |
            Q(email__icontains=search_query)
        )
    
    leads = leads.order_by('-created_at')
    
    context = {
        'leads': leads,
        'status_filter': status_filter,
        'search_query': search_query,
        'status_choices': Lead.Status.choices,
    }
    return render(request, 'crm/lead_list.html', context)


@login_required
def lead_detail(request, pk):
    lead = get_object_or_404(Lead, pk=pk)
    followups = lead.followups.order_by('-followup_date')
    
    context = {
        'lead': lead,
        'followups': followups,
    }
    return render(request, 'crm/lead_detail.html', context)


@login_required
def lead_create(request):
    if request.method == 'POST':
        form = LeadForm(request.POST)
        if form.is_valid():
            lead = form.save(commit=False)
            lead.created_by = request.user
            if lead.sales_region is None and request.user.sales_region:
                lead.sales_region = request.user.sales_region
            lead.save()
            messages.success(request, '线索创建成功')
            return redirect('crm:lead_detail', pk=lead.pk)
    else:
        form = LeadForm(initial={
            'sales_region': request.user.sales_region,
        })
    
    context = {
        'form': form,
    }
    return render(request, 'crm/lead_form.html', context)


@login_required
def lead_convert(request, pk):
    lead = get_object_or_404(Lead, pk=pk)
    
    if lead.status == Lead.Status.CONVERTED:
        messages.error(request, '该线索已转化为客户')
        return redirect('crm:lead_detail', pk=pk)
    
    if request.method == 'POST':
        customer = Customer.objects.create(
            lead=lead,
            name=lead.name,
            customer_type=Customer.CustomerType.ENTERPRISE,
            contact_person=lead.contact_person,
            phone=lead.phone,
            mobile=lead.mobile,
            email=lead.email,
            address=lead.address,
            industry=lead.industry,
            sales_region=lead.sales_region,
            owner=lead.assigned_to or request.user,
            description=lead.description,
            created_by=request.user
        )
        
        lead.status = Lead.Status.CONVERTED
        lead.converted_at = timezone.now()
        lead.save()
        
        messages.success(request, f'线索已成功转化为客户: {customer.name}')
        return redirect('crm:customer_detail', pk=customer.pk)
    
    context = {
        'lead': lead,
    }
    return render(request, 'crm/lead_convert.html', context)


@login_required
def lead_import(request):
    if request.method == 'POST':
        if 'download_template' in request.POST:
            return _download_import_template(request)
        
        form = LeadImportForm(request.POST, request.FILES)
        if form.is_valid():
            file = form.cleaned_data['file']
            update_existing = form.cleaned_data.get('update_existing', True)
            
            file_ext = file.name.split('.')[-1].lower()
            file_content = file.read()
            
            importer = LeadImporter(request=request)
            
            try:
                if file_ext in ['xlsx', 'xls']:
                    result = importer.import_from_excel(file_content)
                elif file_ext == 'csv':
                    result = importer.import_from_csv(file_content)
                else:
                    messages.error(request, '不支持的文件格式')
                    return redirect('crm:lead_import')
                
                if result['errors']:
                    for error in result['errors'][:10]:
                        messages.error(request, error)
                    if len(result['errors']) > 10:
                        messages.warning(request, f'... 还有 {len(result["errors"]) - 10} 条错误')
                
                if result['warnings']:
                    for warning in result['warnings'][:5]:
                        messages.warning(request, warning)
                
                success_msg = []
                if result['imported_count'] > 0:
                    success_msg.append(f'新增 {result["imported_count"]} 条线索')
                if result['updated_count'] > 0:
                    success_msg.append(f'更新 {result["updated_count"]} 条线索')
                if result['skipped_count'] > 0:
                    success_msg.append(f'跳过 {result["skipped_count"]} 条')
                
                if success_msg:
                    messages.success(request, '导入完成：' + '，'.join(success_msg))
                
                return redirect('crm:lead_list')
                
            except Exception as e:
                messages.error(request, f'导入失败：{str(e)}')
                return redirect('crm:lead_import')
    else:
        form = LeadImportForm()
    
    context = {
        'form': form,
        'template_fields': LeadImporter.get_import_template(),
    }
    return render(request, 'crm/lead_import.html', context)


def _download_import_template(request):
    wb = LeadImporter.generate_template_excel()
    if wb is None:
        messages.error(request, '请先安装 openpyxl 库以支持Excel模板下载')
        return redirect('crm:lead_import')
    
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    
    response = HttpResponse(
        output,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=线索导入模板.xlsx'
    return response


@login_required
def customer_list(request):
    search_query = request.GET.get('q', '')
    vip_filter = request.GET.get('vip', '')
    
    customers = Customer.objects.select_related(
        'industry', 'sales_region', 'owner'
    )
    
    if vip_filter:
        customers = customers.filter(is_vip=(vip_filter == '1'))
    
    if search_query:
        customers = customers.filter(
            Q(name__icontains=search_query) |
            Q(contact_person__icontains=search_query) |
            Q(phone__icontains=search_query) |
            Q(mobile__icontains=search_query) |
            Q(email__icontains=search_query)
        )
    
    customers = customers.order_by('-created_at')
    
    context = {
        'customers': customers,
        'search_query': search_query,
        'vip_filter': vip_filter,
    }
    return render(request, 'crm/customer_list.html', context)


@login_required
def customer_detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    contacts = customer.contacts.all()
    contracts = customer.contracts.order_by('-sign_date')
    followups = customer.followups.order_by('-followup_date')[:10]
    services = customer.service_tickets.order_by('-created_at')[:10]
    
    context = {
        'customer': customer,
        'contacts': contacts,
        'contracts': contracts,
        'followups': followups,
        'services': services,
    }
    return render(request, 'crm/customer_detail.html', context)


@login_required
def customer_create(request):
    if request.method == 'POST':
        form = CustomerForm(request.POST)
        if form.is_valid():
            customer = form.save(commit=False)
            customer.created_by = request.user
            if customer.sales_region is None and request.user.sales_region:
                customer.sales_region = request.user.sales_region
            if customer.owner is None:
                customer.owner = request.user
            customer.save()
            messages.success(request, '客户档案创建成功')
            return redirect('crm:customer_detail', pk=customer.pk)
    else:
        form = CustomerForm(initial={
            'sales_region': request.user.sales_region,
            'owner': request.user,
        })
    
    context = {
        'form': form,
    }
    return render(request, 'crm/customer_form.html', context)


@login_required
def followup_list(request):
    followups = FollowUp.objects.select_related(
        'lead', 'customer', 'created_by'
    ).order_by('-followup_date')
    
    context = {
        'followups': followups,
    }
    return render(request, 'crm/followup_list.html', context)


@login_required
def followup_create(request):
    if request.method == 'POST':
        form = FollowUpForm(request.POST)
        if form.is_valid():
            followup = form.save(commit=False)
            followup.created_by = request.user
            followup.save()
            messages.success(request, '跟进记录创建成功')
            
            if followup.lead:
                return redirect('crm:lead_detail', pk=followup.lead.pk)
            elif followup.customer:
                return redirect('crm:customer_detail', pk=followup.customer.pk)
            return redirect('crm:followup_list')
    else:
        form = FollowUpForm(initial={
            'followup_date': timezone.now(),
        })
    
    context = {
        'form': form,
    }
    return render(request, 'crm/followup_form.html', context)


@login_required
def contract_list(request):
    status_filter = request.GET.get('status', '')
    search_query = request.GET.get('q', '')
    
    contracts = Contract.objects.select_related(
        'customer', 'salesperson', 'sales_region'
    )
    
    if status_filter:
        contracts = contracts.filter(status=status_filter)
    
    if search_query:
        contracts = contracts.filter(
            Q(contract_no__icontains=search_query) |
            Q(name__icontains=search_query) |
            Q(customer__name__icontains=search_query)
        )
    
    contracts = contracts.order_by('-created_at')
    
    context = {
        'contracts': contracts,
        'status_filter': status_filter,
        'search_query': search_query,
        'status_choices': Contract.Status.choices,
    }
    return render(request, 'crm/contract_list.html', context)


@login_required
def contract_detail(request, pk):
    contract = get_object_or_404(Contract, pk=pk)
    
    context = {
        'contract': contract,
    }
    return render(request, 'crm/contract_detail.html', context)


@login_required
def contract_create(request):
    customer_id = request.GET.get('customer')
    customer = None
    
    if customer_id:
        customer = get_object_or_404(Customer, pk=customer_id)
    
    if request.method == 'POST':
        form = ContractForm(request.POST)
        if form.is_valid():
            contract = form.save(commit=False)
            contract.salesperson = request.user
            if contract.sales_region is None and request.user.sales_region:
                contract.sales_region = request.user.sales_region
            contract.created_by = request.user
            contract.save()
            messages.success(request, '合同创建成功')
            return redirect('crm:contract_detail', pk=contract.pk)
    else:
        form = ContractForm(initial={
            'customer': customer,
            'sales_region': request.user.sales_region,
        })
    
    context = {
        'form': form,
        'customer': customer,
    }
    return render(request, 'crm/contract_form.html', context)


@login_required
def service_list(request):
    status_filter = request.GET.get('status', '')
    
    services = ServiceTicket.objects.select_related(
        'customer', 'contract', 'assigned_to'
    )
    
    if status_filter:
        services = services.filter(status=status_filter)
    
    services = services.order_by('-priority', '-created_at')
    
    context = {
        'services': services,
        'status_filter': status_filter,
        'status_choices': ServiceTicket.Status.choices,
    }
    return render(request, 'crm/service_list.html', context)


@login_required
def service_detail(request, pk):
    service = get_object_or_404(ServiceTicket, pk=pk)
    progress = service.progress_records.order_by('-created_at')
    
    context = {
        'service': service,
        'progress': progress,
    }
    return render(request, 'crm/service_detail.html', context)


@login_required
def service_create(request):
    customer_id = request.GET.get('customer')
    customer = None
    
    if customer_id:
        customer = get_object_or_404(Customer, pk=customer_id)
    
    if request.method == 'POST':
        form = ServiceTicketForm(request.POST)
        if form.is_valid():
            service = form.save(commit=False)
            service.created_by = request.user
            service.save()
            messages.success(request, '服务工单创建成功')
            return redirect('crm:service_detail', pk=service.pk)
    else:
        form = ServiceTicketForm(initial={
            'customer': customer,
        })
    
    context = {
        'form': form,
        'customer': customer,
    }
    return render(request, 'crm/service_form.html', context)


@login_required
def source_list(request):
    sources = Source.objects.all()
    context = {
        'sources': sources,
    }
    return render(request, 'crm/source_list.html', context)


@login_required
def industry_list(request):
    industries = Industry.objects.select_related('parent').all()
    context = {
        'industries': industries,
    }
    return render(request, 'crm/industry_list.html', context)
