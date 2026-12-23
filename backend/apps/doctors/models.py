import datetime
from django.core.exceptions import ValidationError
from django.db import models
from config.validators import validate_uploaded_image
from apps.specialities.models import Speciality


class Doctor(models.Model):
    doctor_code = models.CharField(max_length=32, unique=True, db_index=True)
    full_name = models.CharField(max_length=150, db_index=True)
    profile_image = models.ImageField(
        upload_to="doctors/",
        null=True,
        blank=True,
        validators=[validate_uploaded_image],
    )
    default_image_path = models.CharField(max_length=255, blank=True, default="/static/images/doctor_cardio_portrait.png")
    qualification = models.CharField(max_length=200)
    speciality = models.ForeignKey(
        Speciality,
        on_delete=models.PROTECT,
        related_name="doctors",
    )
    experience_years = models.PositiveSmallIntegerField(default=1)
    mobile_number = models.CharField(max_length=20, unique=True, db_index=True)
    email = models.EmailField(unique=True, max_length=254, db_index=True)
    consultation_days = models.CharField(max_length=120, default="Monday to Saturday")
    consultation_start_time = models.TimeField(default=datetime.time(9, 0))
    consultation_end_time = models.TimeField(default=datetime.time(13, 0))
    timings_label = models.CharField(max_length=150, blank=True, default="")
    bio = models.TextField(blank=True, default="")
    is_available = models.BooleanField(default=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hms_doctors"
        ordering = ["speciality__name", "full_name"]
        indexes = [
            models.Index(fields=["speciality", "is_active", "is_available"]),
        ]

    def clean(self):
        if self.speciality_id and self.speciality.slug not in ("cardiology", "physiotherapy"):
            raise ValidationError("Doctor speciality must be Cardiology or Physiotherapy.")
        if self.consultation_start_time and self.consultation_end_time:
            if self.consultation_start_time >= self.consultation_end_time:
                raise ValidationError("Consultation end time must be after start time.")

    def save(self, *args, **kwargs):
        if not self.doctor_code:
            prefix = "CARD" if (self.speciality_id and self.speciality.slug == "cardiology") else "PHYS"
            count = Doctor.objects.count() + 1
            candidate = f"DOC-{prefix}-{count:03d}"
            while Doctor.objects.filter(doctor_code=candidate).exists():
                count += 1
                candidate = f"DOC-{prefix}-{count:03d}"
            self.doctor_code = candidate
        if not self.timings_label and self.consultation_start_time and self.consultation_end_time:
            start_s = self.consultation_start_time.strftime("%I:%M %p").lstrip("0")
            end_s = self.consultation_end_time.strftime("%I:%M %p").lstrip("0")
            self.timings_label = f"{self.consultation_days} ({start_s} – {end_s})"
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.full_name} ({self.speciality.name})"
