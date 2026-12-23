import datetime
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class AllowedSpeciality(models.TextChoices):
    CARDIOLOGY = "cardiology", "Cardiology"
    PHYSIOTHERAPY = "physiotherapy", "Physiotherapy"


class Speciality(models.Model):
    """
    Strictly supports ONLY Cardiology and Physiotherapy.
    No additional speciality may be created.
    """
    slug = models.CharField(
        max_length=32,
        unique=True,
        choices=AllowedSpeciality.choices,
        db_index=True,
    )
    name = models.CharField(max_length=64, unique=True)
    description = models.TextField(blank=True, default="")
    working_days = models.CharField(max_length=100, default="Monday to Saturday")
    start_time = models.TimeField(default=datetime.time(9, 0))
    end_time = models.TimeField(default=datetime.time(13, 0))
    timings_display = models.CharField(max_length=120, default="9:00 AM – 1:00 PM")
    emergency_available = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hms_specialities"
        verbose_name = "Speciality"
        verbose_name_plural = "Specialities"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                check=Q(slug__in=["cardiology", "physiotherapy"]),
                name="speciality_only_cardiology_or_physiotherapy",
            )
        ]

    def clean(self):
        if self.slug not in ("cardiology", "physiotherapy"):
            raise ValidationError("Only Cardiology and Physiotherapy specialities are supported.")
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError("End time must be after start time.")

    def save(self, *args, **kwargs):
        if self.slug:
            self.slug = self.slug.lower().strip()
        if self.slug == "cardiology" and not self.name:
            self.name = "Cardiology"
        elif self.slug == "physiotherapy" and not self.name:
            self.name = "Physiotherapy"
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
