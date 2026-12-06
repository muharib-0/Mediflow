from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Django's user admin (proper password hashing form), adapted to email login.

    Google OAuth tokens are deliberately not shown: staff never need them,
    and they grant access to the user's calendar.
    """
    ordering = ('email',)
    list_display = ('email', 'clinic', 'first_name', 'last_name', 'role', 'email_verified', 'is_active', 'is_staff')
    list_filter = ('clinic', 'role', 'email_verified', 'is_active', 'is_staff')
    search_fields = ('email', 'first_name', 'last_name')
    readonly_fields = ('created_at', 'updated_at', 'last_login', 'date_joined')
    fieldsets = (
        (None, {'fields': ('email', 'username', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'phone_number', 'avatar')}),
        ('Clinic and role', {'fields': ('clinic', 'role', 'manages_clinic', 'email_verified', 'is_active')}),
        ('Staff permissions', {'fields': ('is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Dates', {'fields': ('last_login', 'date_joined', 'created_at', 'updated_at')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'clinic', 'role', 'password1', 'password2'),
        }),
    )
