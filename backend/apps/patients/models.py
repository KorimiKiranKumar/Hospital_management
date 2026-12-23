from django.db import models
from django.utils import timezone
from config.validators import validate_uploaded_image
from apps.accounts.models import User


class GenderChoices(models.TextChoices):
    MALE = "MALE", "Male"
    FEMALE = "FEMALE", "Female"
    OTHER = "OTHER", "Other"


class Patient(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="patient_profile")
    patient_code = models.CharField(max_length=32, unique=True, db_index=True)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=12, choices=GenderChoices.choices, db_index=True)
    address = models.TextField()
    blood_group = models.CharField(max_length=8, blank=True, default="")
    emergency_contact = models.CharField(max_length=20, blank=True, default="")
    profile_image = models.ImageField(
        upload_to="patients/",
        null=True,
        blank=True,
        validators=[validate_uploaded_image],
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hms_patients"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["gender", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.patient_code:
            year = timezone.localdate().year
            seq = Patient.objects.count() + 1
            candidate = f"PT-{year}-{seq:04d}"
            while Patient.objects.filter(patient_code=candidate).exists():
                seq += 1
                candidate = f"PT-{year}-{seq:04d}"
            self.patient_code = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.full_name} ({self.patient_code})"
