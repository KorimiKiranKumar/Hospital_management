from rest_framework import serializers
from apps.accounts.serializers import normalize_mobile
from apps.specialities.models import Speciality
from .models import Doctor


class DoctorSerializer(serializers.ModelSerializer):
    speciality_slug = serializers.CharField(source="speciality.slug", read_only=True)
    speciality_name = serializers.CharField(source="speciality.name", read_only=True)
    speciality = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Speciality.objects.filter(slug__in=["cardiology", "physiotherapy"]),
    )
    profile_image_url = serializers.SerializerMethodField()
    availability_status = serializers.SerializerMethodField()

    class Meta:
        model = Doctor
        fields = [
            "id",
            "doctor_code",
            "full_name",
            "profile_image",
            "profile_image_url",
            "qualification",
            "speciality",
            "speciality_slug",
            "speciality_name",
            "experience_years",
            "mobile_number",
            "email",
            "consultation_days",
            "consultation_start_time",
            "consultation_end_time",
            "timings_label",
            "bio",
            "is_available",
            "is_active",
            "availability_status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "profile_image_url", "availability_status"]
        extra_kwargs = {
            "doctor_code": {"required": False},
        }

    def get_profile_image_url(self, obj):
        if obj.profile_image:
            request = self.context.get("request")
            return request.build_absolute_uri(obj.profile_image.url) if request else obj.profile_image.url
        return obj.default_image_path or "/static/images/doctor_cardio_portrait.png"

    def get_availability_status(self, obj):
        if not obj.is_active:
            return "INACTIVE"
        return "AVAILABLE" if obj.is_available else "UNAVAILABLE"

    def validate_mobile_number(self, value):
        mobile = normalize_mobile(value)
        qs = Doctor.objects.filter(mobile_number=mobile)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A doctor with this mobile number already exists.")
        return mobile

    def validate_email(self, value):
        email = value.lower().strip()
        qs = Doctor.objects.filter(email=email)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A doctor with this email address already exists.")
        return email

    def validate_doctor_code(self, value):
        code = value.strip().upper()
        if not code:
            return ""
        qs = Doctor.objects.filter(doctor_code=code)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A doctor with this Doctor ID already exists.")
        return code

    def validate_experience_years(self, value):
        if value < 0 or value > 70:
            raise serializers.ValidationError("Experience must be between 0 and 70 years.")
        return value

    def to_internal_value(self, data):
        # Accept speciality as id, slug, or name gracefully
        if hasattr(data, "copy"):
            mutable = data.copy()
        else:
            mutable = dict(data)
        spec_val = mutable.get("speciality")
        if spec_val is not None:
            s = str(spec_val).strip().lower()
            if s.isdigit():
                spec_obj = Speciality.objects.filter(pk=int(s)).first()
                if spec_obj:
                    mutable["speciality"] = spec_obj.slug
            elif s in ("cardiology", "physiotherapy"):
                mutable["speciality"] = s
            else:
                raise serializers.ValidationError({"speciality": "Only Cardiology and Physiotherapy specialities are allowed."})
        return super().to_internal_value(mutable)

    def validate(self, attrs):
        start = attrs.get("consultation_start_time", getattr(self.instance, "consultation_start_time", None))
        end = attrs.get("consultation_end_time", getattr(self.instance, "consultation_end_time", None))
        if start and end and start >= end:
            raise serializers.ValidationError({"consultation_end_time": "End time must be later than start time."})
        return attrs
