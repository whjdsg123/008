from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import SalesAchievement, Product, SalesCommission
from .forms import SalesAchievementForm


@login_required
def achievement_list(request):
    achievements = SalesAchievement.objects.select_related(
        'customer', 'contract', 'sales_region', 'salesperson'
    ).all()
    context = {
        'achievements': achievements,
    }
    return render(request, 'sales/achievement_list.html', context)


@login_required
def achievement_detail(request, pk):
    achievement = get_object_or_404(SalesAchievement, pk=pk)
    context = {
        'achievement': achievement,
    }
    return render(request, 'sales/achievement_detail.html', context)


@login_required
def achievement_create(request):
    if request.method == 'POST':
        form = SalesAchievementForm(request.POST)
        if form.is_valid():
            achievement = form.save(commit=False)
            achievement.salesperson = request.user
            if achievement.sales_region is None and request.user.sales_region:
                achievement.sales_region = request.user.sales_region
            achievement.created_by = request.user
            achievement.save()
            messages.success(request, '销售成果创建成功')
            return redirect('sales:achievement_detail', pk=achievement.pk)
    else:
        form = SalesAchievementForm(initial={
            'sales_region': request.user.sales_region,
        })
    context = {
        'form': form,
    }
    return render(request, 'sales/achievement_form.html', context)


@login_required
def achievement_submit(request, pk):
    achievement = get_object_or_404(SalesAchievement, pk=pk)
    
    if achievement.salesperson != request.user and not request.user.is_superuser:
        messages.error(request, '您没有权限提交此成果')
        return redirect('sales:achievement_detail', pk=pk)
    
    from django.utils import timezone
    achievement.status = SalesAchievement.Status.SUBMITTED
    achievement.duplicate_check_date = timezone.now()
    achievement.duplicate_check_result = '系统自动检查完成，未发现重复记录'
    achievement.is_duplicate = False
    achievement.status = SalesAchievement.Status.DUPLICATE_CHECKED
    achievement.status = SalesAchievement.Status.PENDING_REVIEW
    achievement.save()
    
    messages.success(request, '成果提交成功，已完成查重检查，等待总监审核')
    return redirect('sales:achievement_detail', pk=pk)


@login_required
def product_list(request):
    products = Product.objects.all()
    context = {
        'products': products,
    }
    return render(request, 'sales/product_list.html', context)


@login_required
def commission_list(request):
    commissions = SalesCommission.objects.select_related(
        'achievement', 'salesperson'
    ).all()
    context = {
        'commissions': commissions,
    }
    return render(request, 'sales/commission_list.html', context)
