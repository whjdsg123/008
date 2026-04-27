from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Q
from .models import Notification, TodoTask, NotificationPreference
from .forms import TodoTaskForm


@login_required
def notification_list(request):
    notifications = Notification.objects.filter(
        recipient=request.user,
        channel=Notification.Channel.IN_APP
    ).select_related('sender').order_by('-created_at')
    
    unread_count = notifications.filter(is_read=False).count()
    
    context = {
        'notifications': notifications,
        'unread_count': unread_count,
    }
    return render(request, 'notifications/notification_list.html', context)


@login_required
def notification_detail(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=['is_read', 'read_at', 'updated_at'])
    
    context = {
        'notification': notification,
    }
    return render(request, 'notifications/notification_detail.html', context)


@login_required
def mark_as_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=['is_read', 'read_at', 'updated_at'])
        messages.success(request, '消息已标记为已读')
    else:
        messages.info(request, '消息已读过')
    
    return redirect('notifications:notification_list')


@login_required
def mark_all_as_read(request):
    count = Notification.objects.filter(
        recipient=request.user,
        channel=Notification.Channel.IN_APP,
        is_read=False
    ).update(is_read=True, read_at=timezone.now())
    
    if count > 0:
        messages.success(request, f'已标记 {count} 条消息为已读')
    else:
        messages.info(request, '没有未读消息')
    
    return redirect('notifications:notification_list')


@login_required
def todo_list(request):
    status_filter = request.GET.get('status', 'pending')
    
    filters = Q(assignee=request.user)
    
    if status_filter == 'pending':
        filters &= Q(status__in=[
            TodoTask.Status.PENDING,
            TodoTask.Status.IN_PROGRESS
        ])
    elif status_filter == 'completed':
        filters &= Q(status=TodoTask.Status.COMPLETED)
    elif status_filter == 'cancelled':
        filters &= Q(status__in=[
            TodoTask.Status.CANCELLED,
            TodoTask.Status.EXPIRED
        ])
    
    todos = TodoTask.objects.filter(filters).select_related(
        'assigner', 'parent_task'
    ).order_by('-priority', 'due_date')
    
    pending_count = TodoTask.objects.filter(
        assignee=request.user,
        status__in=[TodoTask.Status.PENDING, TodoTask.Status.IN_PROGRESS]
    ).count()
    
    context = {
        'todos': todos,
        'status_filter': status_filter,
        'pending_count': pending_count,
    }
    return render(request, 'notifications/todo_list.html', context)


@login_required
def todo_detail(request, pk):
    todo = get_object_or_404(TodoTask, pk=pk, assignee=request.user)
    context = {
        'todo': todo,
    }
    return render(request, 'notifications/todo_detail.html', context)


@login_required
def todo_create(request):
    if request.method == 'POST':
        form = TodoTaskForm(request.POST)
        if form.is_valid():
            todo = form.save(commit=False)
            todo.assignee = request.user
            todo.assigner = request.user
            todo.save()
            messages.success(request, '任务创建成功')
            return redirect('notifications:todo_detail', pk=todo.pk)
    else:
        form = TodoTaskForm()
    
    context = {
        'form': form,
    }
    return render(request, 'notifications/todo_form.html', context)


@login_required
def todo_complete(request, pk):
    todo = get_object_or_404(TodoTask, pk=pk, assignee=request.user)
    
    if todo.status == TodoTask.Status.COMPLETED:
        messages.info(request, '任务已完成')
        return redirect('notifications:todo_detail', pk=pk)
    
    if request.method == 'POST':
        comments = request.POST.get('comments', '')
        todo.complete(user=request.user, comments=comments)
        messages.success(request, '任务已完成')
        return redirect('notifications:todo_detail', pk=pk)
    
    context = {
        'todo': todo,
    }
    return render(request, 'notifications/todo_complete.html', context)


@login_required
def preferences_view(request):
    try:
        preference = request.user.notification_preferences
    except NotificationPreference.DoesNotExist:
        preference = NotificationPreference.objects.create(user=request.user)
    
    from .forms import NotificationPreferenceForm
    
    if request.method == 'POST':
        form = NotificationPreferenceForm(request.POST, instance=preference)
        if form.is_valid():
            form.save()
            messages.success(request, '通知偏好设置已保存')
            return redirect('notifications:preferences')
    else:
        form = NotificationPreferenceForm(instance=preference)
    
    context = {
        'form': form,
        'preference': preference,
    }
    return render(request, 'notifications/preferences.html', context)
