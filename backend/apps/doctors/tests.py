from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.models import User
from apps.specialities.models import Speciality


class DoctorTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser("adm@hsp.org", "Admin", "9111111111", "AdminPass123!")
        self.cardio = Speciality.objects.create(slug="cardiology", name="Cardiology")
        self.client.force_authenticate(user=self.admin)

    def test_admin_can_add_doctor_only_for_allowed_speciality(self):
        res = self.client.post("/api/doctors/", {
            "full_name": "Dr. Rajesh Menon",
            "qualification": "MD, DM (Cardiology)",
            "speciality": "cardiology",
            "experience_years": 14,
            "mobile_number": "9812345678",
            "email": "rajesh@medicareplus.org",
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        bad = self.client.post("/api/doctors/", {
            "full_name": "Dr. Invalid",
            "qualification": "MD",
            "speciality": "orthopedics",
            "experience_years": 5,
            "mobile_number": "9812345679",
            "email": "bad@medicareplus.org",
        }, format="json")
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
