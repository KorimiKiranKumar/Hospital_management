from django.db import models
from apps.accounts.models import User


class NotificationEvent(models.TextChoices):
    PATIENT_REGISTRATION = "PATIENT_REGISTRATION", "Patient Registration"
    APPOINTMENT_REQUEST = "APPOINTMENT_REQUEST", "Appointment Request"
    EMERGENCY_REQUEST = "EMERGENCY_REQUEST", "Emergency Appointment Request"
    APPOINTMENT_CONFIRMATION = "APPOINTMENT_CONFIRMATION", "Appointment Confirmation"
    APPOINTMENT_REJECTION = "APPOINTMENT_REJECTION", "Appointment Rejection"
    APPOINTMENT_CANCELLATION = "APPOINTMENT_CANCELLATION", "Appointment Cancellation"
    APPOINTMENT_RESCHEDULE = "APPOINTMENT_RESCHEDULE", "Appointment Rescheduling"
    APPOINTMENT_COMPLETED = "APPOINTMENT_COMPLETED", "Appointment Completed"
    PAYMENT_VERIFICATION = "PAYMENT_VERIFICATION", "Payment Verification"
    APPOINTMENT_REMINDER = "APPOINTMENT_REMINDER", "Appointment Reminder"


class Notification(models.Model):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    event_type = models.CharField(max_length=40, choices=NotificationEvent.choices, db_index=True)
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_appointment_id = models.IntegerField(null=True, blank=True, db_index=True)
    related_payment_id = models.IntegerField(null=True, blank=True, db_index=True)
    dedupe_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "hms_notifications"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"]),
        ]

    def __str__(self):
        return f"[{self.event_type}] {self.title} -> {self.recipient.email}"
