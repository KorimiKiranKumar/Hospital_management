from django.db import models
from django.utils import timezone

from apps.accounts.models import User
from apps.patients.models import Patient


class PaymentStatus(models.TextChoices):
    UNPAID = "UNPAID", "Unpaid"
    PAID_OFFLINE = "PAID_OFFLINE", "Paid Offline"
    REFUNDED = "REFUNDED", "Refunded"


class PaymentMethod(models.TextChoices):
    OFFLINE = "OFFLINE", "Offline payment at hospital reception"


class Payment(models.Model):
    """OFFLINE-ONLY payment model linked 1-to-1 with an Appointment."""
    payment_code = models.CharField(max_length=32, unique=True, db_index=True)
    appointment = models.OneToOneField(
        "appointments.Appointment",
        on_delete=models.CASCADE,
        related_name="payment",
    )
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.OFFLINE,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
        db_index=True,
    )
    payment_date = models.DateTimeField(null=True, blank=True, db_index=True)
    receipt_number = models.CharField(max_length=40, unique=True, null=True, blank=True, db_index=True)
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_payments",
    )
    verification_timestamp = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hms_payments"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["payment_status", "payment_date"]),
            models.Index(fields=["patient", "payment_status"]),
        ]

    def generate_receipt_number(self) -> str:
        year = timezone.localdate().year
        seq = Payment.objects.exclude(receipt_number__isnull=True).count() + 1001
        candidate = f"RCP-{year}-{seq:04d}"
        while Payment.objects.filter(receipt_number=candidate).exists():
            seq += 1
            candidate = f"RCP-{year}-{seq:04d}"
        return candidate

    def save(self, *args, **kwargs):
        if not self.payment_code:
            year = timezone.localdate().year
            seq = Payment.objects.count() + 1001
            candidate = f"PAY-{year}-{seq:04d}"
            while Payment.objects.filter(payment_code=candidate).exists():
                seq += 1
                candidate = f"PAY-{year}-{seq:04d}"
            self.payment_code = candidate
        # Enforce offline-only method strictly
        self.payment_method = PaymentMethod.OFFLINE
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.payment_code} ({self.appointment.appointment_code}) - ₹{self.amount} [{self.payment_status}]"


class PaymentHistory(models.Model):
    """Immutable audit log of every payment verification or status transition."""
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="history")
    previous_status = models.CharField(max_length=20, blank=True, default="")
    new_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hms_payment_history"
        ordering = ["-created_at"]
