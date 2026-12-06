from django.contrib import admin

from .models import Clinic


@admin.register(Clinic)
class ClinicAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'practice_type', 'status', 'contact_email', 'created_at', 'activated_at')
    list_filter = ('practice_type', 'status')
    search_fields = ('name', 'slug', 'contact_email')
    readonly_fields = ('setup_code_hash', 'setup_code_expires_at', 'created_at', 'activated_at')
