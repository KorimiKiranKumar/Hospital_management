import datetime
from django.core.exceptions import ValidationError
from django.db import models
from apps.doctors.models import Doctor


class DayOfWeek(models.IntegerChoices):
    MONDAY = 0, "Monday"
    TUESDAY = 1, "Tuesday"
    WEDNESDAY = 2, "Wednesday"
    THURSDAY = 3, "Thursday"
    FRIDAY = 4, "Friday"
    SATURDAY = 5, "Saturday"
    SUNDAY = 6, "Sunday"


class DoctorSchedule(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="schedules")
    day_of_week = models.PositiveSmallIntegerField(choices=DayOfWeek.choices)
    start_time = models.TimeField(default=datetime.time(9, 0))
    end_time = models.TimeField(default=datetime.time(13, 0))
    slot_duration_minutes = models.PositiveSmallIntegerField(default=30)
    is_working_day = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hms_doctor_schedules"
        ordering = ["doctor", "day_of_week"]
        unique_together = [("doctor", "day_of_week")]

    def clean(self):
        if self.is_working_day and self.start_time >= self.end_time:
            raise ValidationError("End time must be after start time.")

    def __str__(self):
        return f"{self.doctor.full_name} - {self.get_day_of_week_display()} ({self.start_time} - {self.end_time})"


class DoctorLeave(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="leaves")
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    reason = models.CharField(max_length=255, blank=True, default="Scheduled Leave")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hms_doctor_leaves"
        ordering = ["-start_date"]

    def clean(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError("Leave end date must be on or after start date.")

    def __str__(self):
        return f"{self.doctor.full_name} Leave: {self.start_date} to {self.end_date}"


class TimeSlotOverride(models.Model):
    """Allows admins to block a specific slot or add an extra custom slot on a given date."""
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="slot_overrides")
    date = models.DateField(db_index=True)
    slot_time = models.TimeField()
    is_blocked = models.BooleanField(default=True)
    reason = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hms_time_slot_overrides"
        ordering = ["date", "slot_time"]
        unique_together = [("doctor", "date", "slot_time")]

    def __str__(self):
        state = "Blocked" if self.is_blocked else "Available Override"
        return f"{self.doctor.full_name} {self.date} {self.slot_time} [{state}]"
