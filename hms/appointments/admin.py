from django.contrib import admin

from .models import Appointment, PatientRecordAccess


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    # Scheduling fields only. Reasons, notes and prescriptions are medical
    # data and stay out of the admin list.
    list_display = ('id', 'patient', 'doctor', 'date', 'start_time', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('patient__email', 'availability__doctor__email')
    list_select_related = ('patient', 'availability', 'availability__doctor')
    fields = ('patient', 'availability', 'status', 'created_at', 'cancelled_at')
    readonly_fields = ('patient', 'availability', 'created_at', 'cancelled_at')


@admin.register(PatientRecordAccess)
class PatientRecordAccessAdmin(admin.ModelAdmin):
    """Read-only audit trail."""
    list_display = ('accessed_at', 'doctor', 'patient', 'record', 'appointment')
    list_filter = ('record',)
    search_fields = ('doctor__email', 'patient__email')
    list_select_related = ('doctor', 'patient', 'appointment')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
