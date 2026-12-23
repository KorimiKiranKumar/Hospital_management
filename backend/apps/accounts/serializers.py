"""Serializers for authentication, user profiles, password flows, and audit logs."""
import re
from django.contrib.auth import password_validation
from django.db import transaction
from rest_framework import serializers

from .models import User, UserRole, AuditLog


MOBILE_RE = re.compile(r"^[0-9+\-\s]{10,15}$")


def normalize_mobile(value: str) -> str:
    digits = re.sub(r"[^0-9]", "", value or "")
    if len(digits) < 10 or len(digits) > 13:
        raise serializers.ValidationError("Enter a valid 10-digit mobile number.")
    return digits[-10:] if len(digits) > 10 and digits.startswith("91") else digits


class UserSummarySerializer(serializers.ModelSerializer):
    patient_id = serializers.SerializerMethodField()
    patient_code = serializers.SerializerMethodField()
    profile_image_url = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "mobile_number",
            "role",
            "designation",
            "is_active",
            "patient_id",
            "patient_code",
            "profile_image_url",
            "created_at",
        ]
        read_only_fields = fields

    def get_patient_id(self, obj):
        if hasattr(obj, "patient_profile"):
            return obj.patient_profile.id
        return None

    def get_patient_code(self, obj):
        if hasattr(obj, "patient_profile"):
            return obj.patient_profile.patient_code
        return None

    def get_profile_image_url(self, obj):
        if hasattr(obj, "patient_profile") and obj.patient_profile.profile_image:
            request = self.context.get("request")
            url = obj.patient_profile.profile_image.url
            return request.build_absolute_uri(url) if request else url
        return "/static/images/patient_avatar.jpeg"


class PatientRegistrationSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    date_of_birth = serializers.DateField()
    gender = serializers.ChoiceField(choices=[("MALE", "Male"), ("FEMALE", "Female"), ("OTHER", "Other")])
    mobile_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    address = serializers.CharField(max_length=500)

    def validate_email(self, value):
        email = value.lower().strip()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email address already exists.")
        return email

    def validate_mobile_number(self, value):
        mobile = normalize_mobile(value)
        if User.objects.filter(mobile_number=mobile).exists():
            raise serializers.ValidationError("An account with this mobile number already exists.")
        return mobile

    def validate_date_of_birth(self, value):
        from django.utils import timezone
        if value >= timezone.localdate():
            raise serializers.ValidationError("Date of birth must be in the past.")
        return value

    def validate(self, attrs):
        confirm = attrs.get("confirm_password")
        if confirm and attrs["password"] != confirm:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        password_validation.validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        from apps.patients.models import Patient
        from apps.notifications.services import notify_user, notify_admins

        validated_data.pop("confirm_password", None)
        dob = validated_data.pop("date_of_birth")
        gender = validated_data.pop("gender")
        address = validated_data.pop("address")
        password = validated_data.pop("password")

        # SECURITY: Always force role=PATIENT regardless of any input supplied by frontend.
        with transaction.atomic():
            user = User.objects.create_user(
                email=validated_data["email"],
                full_name=validated_data["full_name"],
                mobile_number=validated_data["mobile_number"],
                password=password,
                role=UserRole.PATIENT,
            )
            patient = Patient.objects.create(
                user=user,
                date_of_birth=dob,
                gender=gender,
                address=address.strip(),
            )
            notify_user(
                recipient=user,
                event_type="PATIENT_REGISTRATION",
                title="Welcome to Medicare Plus Hospital",
                message=f"Your patient account ({patient.patient_code}) has been created successfully.",
                dedupe_key=f"patient_welcome_{user.id}",
            )
            notify_admins(
                event_type="PATIENT_REGISTRATION",
                title="New Patient Registration",
                message=f"{user.full_name} ({patient.patient_code}) registered on the patient portal.",
                dedupe_key=f"admin_patient_reg_{user.id}",
            )
        return user


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(required=False, allow_blank=True)
    email = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        raw_id = (attrs.get("identifier") or attrs.get("email") or "").strip()
        if not raw_id:
            raise serializers.ValidationError({"identifier": "Email address or mobile number is required."})
        attrs["identifier"] = raw_id
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    def validate(self, attrs):
        confirm = attrs.get("confirm_password")
        if confirm and attrs["new_password"] != confirm:
            raise serializers.ValidationError({"confirm_password": "New passwords do not match."})
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "Current password is incorrect."})
        password_validation.validate_password(attrs["new_password"], user=user)
        return attrs


class ForgotPasswordSerializer(serializers.Serializer):
    identifier = serializers.CharField(required=False, allow_blank=True)
    email = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        val = (attrs.get("identifier") or attrs.get("email") or "").strip()
        if not val:
            raise serializers.ValidationError({"email": "Registered email address or mobile number is required."})
        attrs["identifier"] = val
        return attrs


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=6)
    confirm_password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    def validate(self, attrs):
        confirm = attrs.get("confirm_password")
        if confirm and attrs["new_password"] != confirm:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        password_validation.validate_password(attrs["new_password"])
        return attrs


class AdminProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["full_name", "mobile_number", "designation", "email"]

    def validate_email(self, value):
        email = value.lower().strip()
        qs = User.objects.filter(email=email).exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This email is already in use.")
        return email

    def validate_mobile_number(self, value):
        mobile = normalize_mobile(value)
        qs = User.objects.filter(mobile_number=mobile).exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This mobile number is already in use.")
        return mobile


class AdminCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    mobile_number = serializers.CharField(max_length=20)
    designation = serializers.CharField(max_length=120, required=False, default="Hospital Administrator")
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_email(self, value):
        email = value.lower().strip()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("Email is already registered.")
        return email

    def validate_mobile_number(self, value):
        mobile = normalize_mobile(value)
        if User.objects.filter(mobile_number=mobile).exists():
            raise serializers.ValidationError("Mobile number is already registered.")
        return mobile

    def create(self, validated_data):
        password_validation.validate_password(validated_data["password"])
        return User.objects.create_user(
            email=validated_data["email"],
            full_name=validated_data["full_name"],
            mobile_number=validated_data["mobile_number"],
            designation=validated_data.get("designation", "Hospital Administrator"),
            password=validated_data["password"],
            role=UserRole.ADMIN,
            is_staff=True,
        )


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()
    actor_email = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor_name",
            "actor_email",
            "action",
            "entity_type",
            "entity_id",
            "description",
            "ip_address",
            "created_at",
        ]

    def get_actor_name(self, obj):
        return obj.actor.full_name if obj.actor else "System"

    def get_actor_email(self, obj):
        return obj.actor.email if obj.actor else ""
