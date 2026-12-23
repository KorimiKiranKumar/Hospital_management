import datetime
from rest_framework import serializers
from apps.doctors.models import Doctor
from apps.specialities.models import Speciality
from .models import Appointment, AppointmentType


class AppointmentSerializer(serializers.ModelSerializer):
    patient_id = serializers.IntegerField(source="patient.id", read_only=True)
    patient_code = serializers.CharField(source="patient.patient_code", read_only=True)
    patient_name = serializers.CharField(source="patient.user.full_name", read_only=True)
    patient_mobile = serializers.CharField(source="patient.user.mobile_number", read_only=True)
    patient_email = serializers.EmailField(source="patient.user.email", read_only=True)
    doctor_name = serializers.CharField(source="doctor.full_name", read_only=True)
    doctor_code = serializers.CharField(source="doctor.doctor_code", read_only=True)
    doctor_qualification = serializers.CharField(source="doctor.qualification", read_only=True)
    speciality_name = serializers.CharField(source="speciality.name", read_only=True)
    speciality_slug = serializers.CharField(source="speciality.slug", read_only=True)
    appointment_time_display = serializers.SerializerMethodField()
    payment_id = serializers.SerializerMethodField()
    payment_code = serializers.SerializerMethodField()
    receipt_number = serializers.SerializerMethodField()
    payment_method = serializers.SerializerMethodField()
    verified_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "id",
            "appointment_code",
            "patient_id",
            "patient_code",
            "patient_name",
            "patient_mobile",
            "patient_email",
            "doctor",
            "doctor_code",
            "doctor_name",
            "doctor_qualification",
            "speciality",
            "speciality_slug",
            "speciality_name",
            "appointment_date",
            "appointment_time",
            "appointment_time_display",
            "appointment_type",
            "requested_type",
            "consultation_fee",
            "pricing_note",
            "payment_status",
            "payment_id",
            "payment_code",
            "payment_method",
            "receipt_number",
            "booking_status",
            "patient_notes",
            "admin_notes",
            "rejection_reason",
            "verified_by_name",
            "availability_verified_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_appointment_time_display(self, obj):
        return obj.appointment_time.strftime("%I:%M %p") if obj.appointment_time else ""

    def get_payment_id(self, obj):
        return obj.payment.id if hasattr(obj, "payment") else None

    def get_payment_code(self, obj):
        return obj.payment.payment_code if hasattr(obj, "payment") else None

    def get_receipt_number(self, obj):
        return obj.payment.receipt_number if hasattr(obj, "payment") else None

    def get_payment_method(self, obj):
        return "OFFLINE"

    def get_verified_by_name(self, obj):
        return obj.availability_verified_by.full_name if obj.availability_verified_by else None


class AppointmentCreateSerializer(serializers.Serializer):
    """
    Input serializer for creating an appointment.
    Note: consultation_fee is intentionally NOT accepted from clients.
    """
    doctor = serializers.PrimaryKeyRelatedField(queryset=Doctor.objects.select_related("speciality").all())
    speciality = serializers.CharField(required=False, allow_blank=True)
    appointment_date = serializers.DateField()
    appointment_time = serializers.CharField()
    appointment_type = serializers.ChoiceField(choices=AppointmentType.choices, default=AppointmentType.ADVANCE)
    patient_notes = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")
    # Admin-only optional override when booking on behalf of a patient
    patient_id = serializers.IntegerField(required=False)

    def validate_appointment_time(self, value):
        raw = value.strip()
        for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p"):
            try:
                return datetime.datetime.strptime(raw.upper(), fmt).time().replace(second=0, microsecond=0)
            except ValueError:
                continue
        raise serializers.ValidationError("Invalid time format. Use HH:MM (e.g. 09:30) or HH:MM AM/PM.")

    def validate(self, attrs):
        doctor = attrs["doctor"]
        spec_raw = (attrs.get("speciality") or "").strip().lower()
        if spec_raw:
            if spec_raw.isdigit():
                spec = Speciality.objects.filter(pk=int(spec_raw)).first()
            else:
                spec = Speciality.objects.filter(slug=spec_raw).first()
            if not spec or spec.slug not in ("cardiology", "physiotherapy"):
                raise serializers.ValidationError({"speciality": "Only Cardiology and Physiotherapy are supported."})
            if doctor.speciality_id != spec.id:
                raise serializers.ValidationError({"doctor": f"Selected doctor does not belong to {spec.name}."})
        attrs["speciality_obj"] = doctor.speciality

        if not doctor.is_active:
            raise serializers.ValidationError({"doctor": "Selected doctor is currently inactive."})
        if not doctor.speciality.is_active:
            raise serializers.ValidationError({"speciality": f"{doctor.speciality.name} department is currently unavailable."})
        if attrs["appointment_type"] == AppointmentType.ADVANCE and not doctor.is_available:
            raise serializers.ValidationError({"doctor": "Selected doctor is currently unavailable for advance bookings."})
        return attrs


class AppointmentRescheduleSerializer(serializers.Serializer):
    appointment_date = serializers.DateField()
    appointment_time = serializers.CharField()
    doctor = serializers.PrimaryKeyRelatedField(queryset=Doctor.objects.all(), required=False)
    admin_notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_appointment_time(self, value):
        raw = value.strip()
        for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p"):
            try:
                return datetime.datetime.strptime(raw.upper(), fmt).time().replace(second=0, microsecond=0)
            except ValueError:
                continue
        raise serializers.ValidationError("Invalid time format.")
