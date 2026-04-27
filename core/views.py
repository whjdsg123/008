from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from .models import User


def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'欢迎回来，{user.get_full_name()}！')
            return redirect('dashboard')
        else:
            messages.error(request, '用户名或密码错误')
    return render(request, 'login.html')


def user_logout(request):
    logout(request)
    messages.info(request, '您已成功退出登录')
    return redirect('login')


@login_required
def dashboard(request):
    context = {
        'unread_notifications': 0,
        'pending_tasks': 0,
    }
    return render(request, 'dashboard.html', context)
