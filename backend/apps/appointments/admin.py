from django.contrib import admin
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("appointment_code", "patient", "doctor", "speciality", "appointment_date", "appointment_time", "appointment_type", "consultation_fee", "booking_status", "payment_status")
    list_filter = ("speciality", "appointment_type", "booking_status", "payment_status", "appointment_date")
    search_fields = ("appointment_code", "patient__user__full_name", "doctor__full_name")
