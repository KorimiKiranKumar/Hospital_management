from rest_framework import serializers
from .models import DoctorSchedule, DoctorLeave, TimeSlotOverride


class DoctorScheduleSerializer(serializers.ModelSerializer):
    day_name = serializers.CharField(source="get_day_of_week_display", read_only=True)
    doctor_name = serializers.CharField(source="doctor.full_name", read_only=True)

    class Meta:
        model = DoctorSchedule
        fields = [
            "id",
            "doctor",
            "doctor_name",
            "day_of_week",
            "day_name",
            "start_time",
            "end_time",
            "slot_duration_minutes",
            "is_working_day",
            "updated_at",
        ]
        read_only_fields = ["id", "day_name", "doctor_name", "updated_at"]

    def validate(self, attrs):
        is_working = attrs.get("is_working_day", getattr(self.instance, "is_working_day", True))
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if is_working and start and end and start >= end:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs


class DoctorLeaveSerializer(serializers.ModelSerializer):
    doctor_name = serializers.CharField(source="doctor.full_name", read_only=True)

    class Meta:
        model = DoctorLeave
        fields = ["id", "doctor", "doctor_name", "start_date", "end_date", "reason", "is_active", "created_at"]
        read_only_fields = ["id", "doctor_name", "created_at"]

    def validate(self, attrs):
        if attrs["start_date"] > attrs["end_date"]:
            raise serializers.ValidationError({"end_date": "End date must be on or after start date."})
        return attrs


class TimeSlotOverrideSerializer(serializers.ModelSerializer):
    doctor_name = serializers.CharField(source="doctor.full_name", read_only=True)

    class Meta:
        model = TimeSlotOverride
        fields = ["id", "doctor", "doctor_name", "date", "slot_time", "is_blocked", "reason", "created_at"]
        read_only_fields = ["id", "doctor_name", "created_at"]
