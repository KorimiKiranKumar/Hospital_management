from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from apps.accounts.models import User, UserRole
from .models import Patient


class PatientPrivacyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.u1 = User.objects.create_user("p1@example.com", "Patient One", "9000000011", "Pass12345!", role=UserRole.PATIENT)
        self.p1 = Patient.objects.create(user=self.u1, date_of_birth="1992-01-01", gender="FEMALE", address="Addr 1")
        self.u2 = User.objects.create_user("p2@example.com", "Patient Two", "9000000012", "Pass12345!", role=UserRole.PATIENT)
        self.p2 = Patient.objects.create(user=self.u2, date_of_birth="1990-02-02", gender="MALE", address="Addr 2")

    def test_patient_cannot_access_other_patient_profile(self):
        self.client.force_authenticate(user=self.u1)
        res = self.client.get(f"/api/patients/{self.p2.id}/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_patient_cannot_list_all_patients(self):
        self.client.force_authenticate(user=self.u1)
        res = self.client.get("/api/patients/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
