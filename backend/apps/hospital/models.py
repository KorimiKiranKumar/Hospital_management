from decimal import Decimal
from django.db import models
from config.validators import validate_uploaded_image


class HospitalInfo(models.Model):
    """Singleton configuration model for hospital identity, contact details, location, and fees."""
    name = models.CharField(max_length=200, default="MEDICARE PLUS HOSPITAL")
    tagline = models.CharField(max_length=255, default="Cardiology & Physiotherapy Care")
    logo = models.ImageField(
        upload_to="hospital/",
        null=True,
        blank=True,
        validators=[validate_uploaded_image],
    )
    address = models.TextField(default="142 Healthcare Boulevard, Indiranagar")
    city = models.CharField(max_length=100, default="Bengaluru")
    state = models.CharField(max_length=100, default="Karnataka")
    pin_code = models.CharField(max_length=20, default="560038")
    contact_number = models.CharField(max_length=30, default="+91 80 4123 4567")
    emergency_contact_number = models.CharField(max_length=30, default="+91 80 4123 9999")
    email = models.EmailField(default="care@medicareplushospital.org")
    google_maps_url = models.URLField(max_length=500, default="https://maps.google.com/?q=12.9716,77.5946")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, default=Decimal("12.971600"))
    longitude = models.DecimalField(max_digits=9, decimal_places=6, default=Decimal("77.594600"))
    availability_hours = models.CharField(max_length=100, default="24 Hours / 7 Days")
    emergency_availability = models.CharField(max_length=100, default="24/7 Emergency Support")
    advance_appointment_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("500.00"))
    emergency_appointment_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1000.00"))
    advance_min_days = models.PositiveSmallIntegerField(default=2)
    timezone_name = models.CharField(max_length=64, default="Asia/Kolkata")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hms_hospital_info"
        verbose_name = "Hospital Information"
        verbose_name_plural = "Hospital Information"

    def __str__(self):
        return self.name

    @classmethod
    def get_solo(cls) -> "HospitalInfo":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        # Always enforce singleton row pk=1
        self.pk = 1
        super().save(*args, **kwargs)
