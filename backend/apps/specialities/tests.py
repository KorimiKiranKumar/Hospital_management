import datetime
from django.core.exceptions import ValidationError
from django.test import TestCase
from .models import Speciality


class SpecialityModelTests(TestCase):
    def test_only_two_specialities_allowed(self):
        c = Speciality.objects.create(
            slug="cardiology",
            name="Cardiology",
            start_time=datetime.time(9, 0),
            end_time=datetime.time(13, 0),
            timings_display="9:00 AM – 1:00 PM",
        )
        self.assertEqual(c.slug, "cardiology")
        with self.assertRaises(ValidationError):
            Speciality.objects.create(slug="neurology", name="Neurology")
