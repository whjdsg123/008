from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Budget, ExpenseClaim, BudgetPeriod, ExpenseCategory
from .forms import BudgetForm, ExpenseClaimForm


@login_required
def budget_list(request):
    budgets = Budget.objects.select_related('sales_region', 'period', 'category').all()
    context = {
        'budgets': budgets,
    }
    return render(request, 'budget/budget_list.html', context)


@login_required
def budget_detail(request, pk):
    budget = get_object_or_404(Budget, pk=pk)
    context = {
        'budget': budget,
    }
    return render(request, 'budget/budget_detail.html', context)


@login_required
def budget_create(request):
    if request.method == 'POST':
        form = BudgetForm(request.POST)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.created_by = request.user
            budget.save()
            messages.success(request, '预算创建成功')
            return redirect('budget:budget_detail', pk=budget.pk)
    else:
        form = BudgetForm()
    context = {
        'form': form,
    }
    return render(request, 'budget/budget_form.html', context)


@login_required
def claim_list(request):
    claims = ExpenseClaim.objects.select_related(
        'applicant', 'sales_region', 'budget', 'category'
    ).all()
    context = {
        'claims': claims,
    }
    return render(request, 'budget/claim_list.html', context)


@login_required
def claim_detail(request, pk):
    claim = get_object_or_404(ExpenseClaim, pk=pk)
    context = {
        'claim': claim,
    }
    return render(request, 'budget/claim_detail.html', context)


@login_required
def claim_create(request):
    if request.method == 'POST':
        form = ExpenseClaimForm(request.POST)
        if form.is_valid():
            claim = form.save(commit=False)
            claim.applicant = request.user
            if claim.sales_region is None and request.user.sales_region:
                claim.sales_region = request.user.sales_region
            claim.save()
            messages.success(request, '报销单创建成功')
            return redirect('budget:claim_detail', pk=claim.pk)
    else:
        form = ExpenseClaimForm(initial={
            'sales_region': request.user.sales_region,
        })
    context = {
        'form': form,
    }
    return render(request, 'budget/claim_form.html', context)


@login_required
def claim_submit(request, pk):
    claim = get_object_or_404(ExpenseClaim, pk=pk)
    if claim.applicant != request.user and not request.user.is_superuser:
        messages.error(request, '您没有权限提交此报销单')
        return redirect('budget:claim_detail', pk=pk)
    
    if claim.check_budget():
        claim.status = ExpenseClaim.Status.SUBMITTED
        claim.save()
        messages.success(request, '报销单提交成功，预算检查通过')
    else:
        claim.budget_check_passed = False
        claim.save()
        messages.error(request, f'报销单提交失败：{claim.budget_check_message}')
    
    return redirect('budget:claim_detail', pk=pk)


@login_required
def period_list(request):
    periods = BudgetPeriod.objects.all()
    context = {
        'periods': periods,
    }
    return render(request, 'budget/period_list.html', context)


@login_required
def category_list(request):
    categories = ExpenseCategory.objects.select_related('parent').all()
    context = {
        'categories': categories,
    }
    return render(request, 'budget/category_list.html', context)
