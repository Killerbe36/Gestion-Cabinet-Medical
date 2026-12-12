from django import forms
from django.contrib import admin

from AppointmentApp.models import Appointment


class AppointmentAdminForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = '__all__'


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    form = AppointmentAdminForm
    list_display = (
        'appointment_date',
        'patient',
        'doctor',
        'status',
        'duration_minutes',
    )
    list_filter = ('status', 'doctor', 'patient', 'appointment_date')
    search_fields = (
        'patient__username',
        'patient__first_name',
        'patient__last_name',
        'patient__national_id',
        'doctor__username',
        'doctor__first_name',
        'doctor__last_name',
        'doctor__license_number',
    )
    ordering = ('appointment_date',)
    date_hierarchy = 'appointment_date'
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Appointment details', {
            'fields': ('appointment_date', 'duration_minutes', 'status', 'reason'),
        }),
        ('People', {'fields': ('doctor', 'patient')}),
        ('Prescription', {'fields': ('prescription',)}),
        ('Record timestamps', {'fields': ('created_at', 'updated_at')}),
    )
