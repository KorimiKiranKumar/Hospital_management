from rest_framework import serializers
from .models import Speciality


class SpecialitySerializer(serializers.ModelSerializer):
    doctor_count = serializers.SerializerMethodField()
    assigned_doctors = serializers.SerializerMethodField()

    class Meta:
        model = Speciality
        fields = [
            "id",
            "slug",
            "name",
            "description",
            "working_days",
            "start_time",
            "end_time",
            "timings_display",
            "emergency_available",
            "is_active",
            "doctor_count",
            "assigned_doctors",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "name", "updated_at", "doctor_count", "assigned_doctors"]

    def get_doctor_count(self, obj):
        return obj.doctors.filter(is_active=True).count()

    def get_assigned_doctors(self, obj):
        docs = obj.doctors.filter(is_active=True).values("id", "doctor_code", "full_name", "qualification", "is_available")
        return list(docs)

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and start >= end:
            raise serializers.ValidationError({"end_time": "End time must be later than start time."})
        return attrs
