from rest_framework import serializers
from .models import HospitalInfo


class HospitalInfoSerializer(serializers.ModelSerializer):
    logo_url = serializers.SerializerMethodField()
    full_address = serializers.SerializerMethodField()

    class Meta:
        model = HospitalInfo
        fields = [
            "id",
            "name",
            "tagline",
            "logo",
            "logo_url",
            "address",
            "city",
            "state",
            "pin_code",
            "full_address",
            "contact_number",
            "emergency_contact_number",
            "email",
            "google_maps_url",
            "latitude",
            "longitude",
            "availability_hours",
            "emergency_availability",
            "advance_appointment_fee",
            "emergency_appointment_fee",
            "advance_min_days",
            "timezone_name",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at", "logo_url", "full_address"]

    def get_logo_url(self, obj):
        if obj.logo:
            request = self.context.get("request")
            return request.build_absolute_uri(obj.logo.url) if request else obj.logo.url
        return "/static/images/logo.jpeg"

    def get_full_address(self, obj):
        return f"{obj.address}, {obj.city}, {obj.state} - {obj.pin_code}"

    def validate_advance_appointment_fee(self, value):
        if value < 0:
            raise serializers.ValidationError("Fee cannot be negative.")
        return value

    def validate_emergency_appointment_fee(self, value):
        if value < 0:
            raise serializers.ValidationError("Fee cannot be negative.")
        return value

    def validate_advance_min_days(self, value):
        if value < 1 or value > 30:
            raise serializers.ValidationError("Advance booking window must be between 1 and 30 days.")
        return value
