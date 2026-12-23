from django.contrib import admin
from .models import Speciality


@admin.register(Speciality)
class SpecialityAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "working_days", "start_time", "end_time", "is_active")
    list_filter = ("is_active",)
