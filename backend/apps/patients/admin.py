from django.contrib import admin
from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("patient_code", "user", "gender", "date_of_birth", "created_at")
    list_filter = ("gender",)
    search_fields = ("patient_code", "user__full_name", "user__email", "user__mobile_number")
