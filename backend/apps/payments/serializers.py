from rest_framework import serializers
from .models import Payment, PaymentHistory


class PaymentHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = PaymentHistory
        fields = ["id", "previous_status", "new_status", "changed_by_name", "note", "created_at"]

    def get_changed_by_name(self, obj):
        return obj.changed_by.full_name if obj.changed_by else "System"


class PaymentSerializer(serializers.ModelSerializer):
    appointment_id = serializers.IntegerField(source="appointment.id", read_only=True)
    appointment_code = serializers.CharField(source="appointment.appointment_code", read_only=True)
    appointment_type = serializers.CharField(source="appointment.appointment_type", read_only=True)
    appointment_date = serializers.DateField(source="appointment.appointment_date", read_only=True)
    appointment_time = serializers.SerializerMethodField()
    booking_status = serializers.CharField(source="appointment.booking_status", read_only=True)
    speciality_name = serializers.CharField(source="appointment.speciality.name", read_only=True)
    doctor_name = serializers.CharField(source="appointment.doctor.full_name", read_only=True)
    patient_code = serializers.CharField(source="patient.patient_code", read_only=True)
    patient_name = serializers.CharField(source="patient.user.full_name", read_only=True)
    patient_mobile = serializers.CharField(source="patient.user.mobile_number", read_only=True)
    verified_by_name = serializers.SerializerMethodField()
    payment_method_label = serializers.CharField(source="get_payment_method_display", read_only=True)
    payment_status_label = serializers.CharField(source="get_payment_status_display", read_only=True)
    history = PaymentHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "payment_code",
            "appointment_id",
            "appointment_code",
            "appointment_type",
            "appointment_date",
            "appointment_time",
            "booking_status",
            "speciality_name",
            "doctor_name",
            "patient",
            "patient_code",
            "patient_name",
            "patient_mobile",
            "amount",
            "payment_method",
            "payment_method_label",
            "payment_status",
            "payment_status_label",
            "payment_date",
            "receipt_number",
            "verified_by_name",
            "verification_timestamp",
            "notes",
            "history",
            "created_at",
            "updated_at",
        ]
        # SECURITY: Clients can never write amount, payment_status, receipt_number, verified_by via serializer.
        read_only_fields = fields

    def get_appointment_time(self, obj):
        return obj.appointment.appointment_time.strftime("%I:%M %p") if obj.appointment.appointment_time else ""

    def get_verified_by_name(self, obj):
        return obj.verified_by.full_name if obj.verified_by else None
