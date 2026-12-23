from rest_framework import serializers
from apps.accounts.models import User
from apps.accounts.serializers import normalize_mobile
from .models import Patient


class PatientSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name")
    email = serializers.EmailField(source="user.email")
    mobile_number = serializers.CharField(source="user.mobile_number")
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    profile_image_url = serializers.SerializerMethodField()
    total_appointments = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = [
            "id",
            "user_id",
            "patient_code",
            "full_name",
            "email",
            "mobile_number",
            "date_of_birth",
            "gender",
            "address",
            "blood_group",
            "emergency_contact",
            "profile_image",
            "profile_image_url",
            "is_active",
            "total_appointments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "user_id", "patient_code", "is_active", "total_appointments", "created_at", "updated_at"]

    def get_profile_image_url(self, obj):
        if obj.profile_image:
            request = self.context.get("request")
            return request.build_absolute_uri(obj.profile_image.url) if request else obj.profile_image.url
        return "/static/images/patient_avatar.jpeg"

    def get_total_appointments(self, obj):
        if hasattr(obj, "appointments_count"):
            return obj.appointments_count
        return obj.appointments.count()

    def validate(self, attrs):
        user_data = attrs.get("user", {})
        if "email" in user_data:
            email = user_data["email"].lower().strip()
            qs = User.objects.filter(email=email)
            if self.instance:
                qs = qs.exclude(pk=self.instance.user_id)
            if qs.exists():
                raise serializers.ValidationError({"email": "Email is already in use by another account."})
            user_data["email"] = email
        if "mobile_number" in user_data:
            mobile = normalize_mobile(user_data["mobile_number"])
            qs = User.objects.filter(mobile_number=mobile)
            if self.instance:
                qs = qs.exclude(pk=self.instance.user_id)
            if qs.exists():
                raise serializers.ValidationError({"mobile_number": "Mobile number is already in use."})
            user_data["mobile_number"] = mobile
        return attrs

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if user_data:
            user = instance.user
            for attr, val in user_data.items():
                setattr(user, attr, val)
            user.save()
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        return instance
