from django.contrib import admin
from .models import HospitalInfo


@admin.register(HospitalInfo)
class HospitalInfoAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "contact_number", "emergency_contact_number", "advance_appointment_fee", "emergency_appointment_fee")
