import datetime
from django.test import TestCase
from apps.specialities.models import Speciality
from apps.doctors.models import Doctor
from .models import DoctorSchedule, TimeSlotOverride
from .services import is_slot_bookable


class ScheduleTests(TestCase):
    def setUp(self):
        self.spec = Speciality.objects.create(slug="cardiology", name="Cardiology")
        self.doc = Doctor.objects.create(
            full_name="Dr. Heart",
            qualification="MD",
            speciality=self.spec,
            mobile_number="9888888801",
            email="heart@hsp.org",
            consultation_start_time=datetime.time(9, 0),
            consultation_end_time=datetime.time(13, 0),
        )
        DoctorSchedule.objects.create(doctor=self.doc, day_of_week=0, start_time=datetime.time(9, 0), end_time=datetime.time(13, 0))

    def test_blocked_slot_is_not_bookable(self):
        monday = datetime.date(2026, 12, 28)  # Monday
        TimeSlotOverride.objects.create(doctor=self.doc, date=monday, slot_time=datetime.time(10, 0), is_blocked=True)
        ok, msg = is_slot_bookable(self.doc, monday, datetime.time(10, 0))
        self.assertFalse(ok)
        ok2, _ = is_slot_bookable(self.doc, monday, datetime.time(10, 30))
        self.assertTrue(ok2)
