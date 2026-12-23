from django.contrib import admin
from .models import Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("doctor_code", "full_name", "speciality", "experience_years", "is_available", "is_active")
    list_filter = ("speciality", "is_active", "is_available")
    search_fields = ("doctor_code", "full_name", "email", "mobile_number")
