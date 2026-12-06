from django.contrib import admin, messages
from django.utils import timezone

from .models import Availability, Department, DoctorProfile, FeeGrade


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'patient_label', 'location', 'is_active', 'display_order')
    list_filter = ('is_active',)
    search_fields = ('name', 'code', 'patient_label')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(FeeGrade)
class FeeGradeAdmin(admin.ModelAdmin):
    list_display = ('name', 'fee', 'min_experience_years', 'display_order')


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'department', 'fee_grade', 'qualification', 'is_verified', 'is_available')
    list_filter = ('is_verified', 'is_available', 'department')
    search_fields = ('user__first_name', 'user__last_name', 'user__email', 'qualification')
    readonly_fields = ('verified_at',)
    list_select_related = ('user', 'department')
    actions = ('approve_doctors', 'revoke_approval')

    @admin.display(description='Email')
    def email(self, profile):
        return profile.user.email

    @admin.action(description='Approve selected doctors (credentials checked)')
    def approve_doctors(self, request, queryset):
        updated = queryset.filter(is_verified=False).update(is_verified=True, verified_at=timezone.now())
        self.message_user(request, f'{updated} doctor(s) approved.', messages.SUCCESS)

    @admin.action(description='Revoke approval (hide from patients)')
    def revoke_approval(self, request, queryset):
        updated = queryset.filter(is_verified=True).update(is_verified=False, verified_at=None)
        self.message_user(request, f'{updated} doctor(s) hidden from patients.', messages.WARNING)


@admin.register(Availability)
class AvailabilityAdmin(admin.ModelAdmin):
    list_display = ('doctor', 'date', 'start_time', 'end_time', 'is_booked')
    list_filter = ('is_booked', 'date')
    search_fields = ('doctor__email', 'doctor__last_name')
    list_select_related = ('doctor',)
