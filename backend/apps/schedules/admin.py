from django.contrib import admin
from .models import DoctorSchedule, DoctorLeave, TimeSlotOverride


@admin.register(DoctorSchedule)
class DoctorScheduleAdmin(admin.ModelAdmin):
    list_display = ("doctor", "day_of_week", "start_time", "end_time", "slot_duration_minutes", "is_working_day")
    list_filter = ("day_of_week", "is_working_day")


@admin.register(DoctorLeave)
class DoctorLeaveAdmin(admin.ModelAdmin):
    list_display = ("doctor", "start_date", "end_date", "reason", "is_active")
    list_filter = ("is_active",)


@admin.register(TimeSlotOverride)
class TimeSlotOverrideAdmin(admin.ModelAdmin):
    list_display = ("doctor", "date", "slot_time", "is_blocked", "reason")
    list_filter = ("is_blocked", "date")
