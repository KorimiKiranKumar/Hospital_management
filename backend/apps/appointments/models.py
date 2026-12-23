from decimal import Decimal
from django.db import models
from django.utils import timezone

from apps.accounts.models import User
from apps.patients.models import Patient
from apps.doctors.models import Doctor
from apps.specialities.models import Speciality


class AppointmentType(models.TextChoices):
    EMERGENCY = "EMERGENCY", "Emergency Appointment"
    ADVANCE = "ADVANCE", "Advance Appointment"


class BookingStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    CONFIRMED = "CONFIRMED", "Confirmed"
    REJECTED = "REJECTED", "Rejected"
    RESCHEDULED = "RESCHEDULED", "Rescheduled"
    CANCELLED = "CANCELLED", "Cancelled"
    COMPLETED = "COMPLETED", "Completed"


ACTIVE_BOOKING_STATUSES = (
    BookingStatus.PENDING,
    BookingStatus.CONFIRMED,
    BookingStatus.RESCHEDULED,
)


class Appointment(models.Model):
    appointment_code = models.CharField(max_length=32, unique=True, db_index=True)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="appointments")
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT, related_name="appointments")
    speciality = models.ForeignKey(Speciality, on_delete=models.PROTECT, related_name="appointments")
    appointment_date = models.DateField(db_index=True)
    appointment_time = models.TimeField(db_index=True)
    appointment_type = models.CharField(max_length=16, choices=AppointmentType.choices, db_index=True)
    requested_type = models.CharField(max_length=16, choices=AppointmentType.choices, default=AppointmentType.ADVANCE)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("500.00"))
    pricing_note = models.CharField(max_length=255, blank=True, default="")
    payment_status = models.CharField(max_length=20, default="UNPAID", db_index=True)
    booking_status = models.CharField(
        max_length=20,
        choices=BookingStatus.choices,
        default=BookingStatus.PENDING,
        db_index=True,
    )
    patient_notes = models.TextField(blank=True, default="")
    admin_notes = models.TextField(blank=True, default="")
    rejection_reason = models.TextField(blank=True, default="")
    availability_verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_appointments",
    )
    availability_verified_at = models.DateTimeField(null=True, blank=True)
    # Unique nullable slot lock key ("<doctor_id>:<date>:<HH:MM>") while active; NULL once cancelled/rejected.
    active_slot_key = models.CharField(max_length=80, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hms_appointments"
        ordering = ["-appointment_date", "-appointment_time", "-created_at"]
        indexes = [
            models.Index(fields=["doctor", "appointment_date", "booking_status"]),
            models.Index(fields=["patient", "booking_status"]),
            models.Index(fields=["appointment_type", "booking_status"]),
            models.Index(fields=["speciality", "appointment_date"]),
        ]

    def build_slot_key(self) -> str:
        return f"{self.doctor_id}:{self.appointment_date.isoformat()}:{self.appointment_time.strftime('%H:%M')}"

    def _sync_slot_key(self):
        if self.booking_status in ACTIVE_BOOKING_STATUSES:
            self.active_slot_key = self.build_slot_key()
        else:
            self.active_slot_key = None

    def save(self, *args, **kwargs):
        if not self.appointment_code:
            prefix = "EMG" if self.appointment_type == AppointmentType.EMERGENCY else "APT"
            year = timezone.localdate().year % 100
            seq = Appointment.objects.count() + 1001
            candidate = f"{prefix}-{year}{seq:04d}"
            while Appointment.objects.filter(appointment_code=candidate).exists():
                seq += 1
                candidate = f"{prefix}-{year}{seq:04d}"
            self.appointment_code = candidate
        self._sync_slot_key()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.appointment_code} - {self.patient.user.full_name} / {self.doctor.full_name} ({self.appointment_date})"
