import datetime
from decimal import Decimal
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.models import User, UserRole
from apps.patients.models import Patient
from apps.specialities.models import Speciality
from apps.doctors.models import Doctor
from apps.hospital.models import HospitalInfo
from apps.schedules.models import DoctorSchedule
from .services import calculate_appointment_fee
from .models import AppointmentType


class AppointmentRulesTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        HospitalInfo.get_solo()
        self.admin = User.objects.create_superuser("adm@hsp.org", "Admin", "9100000001", "AdminPass123!")
        self.u1 = User.objects.create_user("pt1@hsp.org", "Patient One", "9100000002", "Pass12345!", role=UserRole.PATIENT)
        self.p1 = Patient.objects.create(user=self.u1, date_of_birth="1994-03-03", gender="FEMALE", address="Addr 1")
        self.u2 = User.objects.create_user("pt2@hsp.org", "Patient Two", "9100000003", "Pass12345!", role=UserRole.PATIENT)
        self.p2 = Patient.objects.create(user=self.u2, date_of_birth="1991-04-04", gender="MALE", address="Addr 2")

        self.cardio = Speciality.objects.create(slug="cardiology", name="Cardiology")
        self.doctor = Doctor.objects.create(
            full_name="Dr. Arjun Nair",
            qualification="MD, DM",
            speciality=self.cardio,
            mobile_number="9100000010",
            email="arjun@hsp.org",
            consultation_start_time=datetime.time(9, 0),
            consultation_end_time=datetime.time(13, 0),
        )
        for d in range(6):
            DoctorSchedule.objects.create(doctor=self.doctor, day_of_week=d, start_time=datetime.time(9, 0), end_time=datetime.time(13, 0))

    def test_exact_fee_rules_dec_23(self):
        booking_date = datetime.date(2026, 12, 23)
        # Dec 23 -> Dec 25 => 2 days => ₹500
        f1 = calculate_appointment_fee(datetime.date(2026, 12, 25), AppointmentType.ADVANCE, booking_date=booking_date)
        self.assertEqual(f1["consultation_fee"], Decimal("500.00"))
        self.assertEqual(f1["effective_type"], AppointmentType.ADVANCE)

        # Dec 23 -> Dec 24 => 1 day => ₹1,000
        f2 = calculate_appointment_fee(datetime.date(2026, 12, 24), AppointmentType.ADVANCE, booking_date=booking_date)
        self.assertEqual(f2["consultation_fee"], Decimal("1000.00"))
        self.assertEqual(f2["effective_type"], AppointmentType.EMERGENCY)

        # Dec 23 -> Dec 23 => 0 days => ₹1,000
        f3 = calculate_appointment_fee(datetime.date(2026, 12, 23), AppointmentType.ADVANCE, booking_date=booking_date)
        self.assertEqual(f3["consultation_fee"], Decimal("1000.00"))

        # Past date rejected
        with self.assertRaises(ValidationError):
            calculate_appointment_fee(datetime.date(2026, 12, 22), AppointmentType.ADVANCE, booking_date=booking_date)

    def test_double_booking_prevented_and_tampered_fee_ignored(self):
        target_date = datetime.date(2026, 12, 28)  # Monday
        self.client.force_authenticate(user=self.u1)
        res1 = self.client.post("/api/appointments/", {
            "doctor": self.doctor.id,
            "speciality": "cardiology",
            "appointment_date": str(target_date),
            "appointment_time": "10:00",
            "appointment_type": "ADVANCE",
            "consultation_fee": 1,  # Attempted tamper — must be ignored!
        }, format="json")
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(str(res1.data["appointment"]["consultation_fee"])), Decimal("500.00"))

        # Second patient tries exact same doctor/date/time -> 409 or 400
        self.client.force_authenticate(user=self.u2)
        res2 = self.client.post("/api/appointments/", {
            "doctor": self.doctor.id,
            "speciality": "cardiology",
            "appointment_date": str(target_date),
            "appointment_time": "10:00",
            "appointment_type": "ADVANCE",
        }, format="json")
        self.assertIn(res2.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT))
