from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, Role, SalesRegion, UserProfile


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = '用户资料'


class UserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'full_name', 'role', 'is_active', 'is_staff')
    list_filter = ('role', 'is_active', 'is_staff', 'groups')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    
    fieldsets = BaseUserAdmin.fieldsets + (
        ('扩展信息', {
            'fields': ('role', 'sales_region')
        }),
    )
    
    def full_name(self, obj):
        return obj.get_full_name()
    full_name.short_description = '姓名'


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'description', 'is_active')
    search_fields = ('name', 'code')
    list_filter = ('is_active',)


@admin.register(SalesRegion)
class SalesRegionAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'manager', 'budget_limit', 'is_active')
    search_fields = ('name', 'code')
    list_filter = ('is_active',)


admin.site.register(User, UserAdmin)
