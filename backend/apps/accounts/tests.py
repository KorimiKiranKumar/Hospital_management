from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from .models import User, UserRole


class AccountsAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            email="admin@medicareplus.org",
            full_name="Hospital Admin",
            mobile_number="9000000001",
            password="AdminPassword123!",
        )
        self.patient_payload = {
            "full_name": "Ananya Sharma",
            "date_of_birth": "1995-05-14",
            "gender": "FEMALE",
            "mobile_number": "9876543210",
            "email": "ananya@example.com",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "address": "12 MG Road, Bengaluru",
            "role": "ADMIN",  # Must be ignored by backend!
        }

    def test_patient_registration_ignores_supplied_role(self):
        res = self.client.post("/api/auth/register/", self.patient_payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["user"]["role"], UserRole.PATIENT)
        self.assertIn("access", res.data["tokens"])
        self.assertIn("refresh", res.data["tokens"])

    def test_duplicate_email_rejected(self):
        self.client.post("/api/auth/register/", self.patient_payload, format="json")
        dup = dict(self.patient_payload, mobile_number="9876543211")
        res = self.client.post("/api/auth/register/", dup, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patient_login_and_admin_login_separation(self):
        self.client.post("/api/auth/register/", self.patient_payload, format="json")
        # Patient login succeeds
        res = self.client.post("/api/auth/login/", {"identifier": "ananya@example.com", "password": "StrongPassword123!"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        patient_token = res.data["tokens"]["access"]

        # Patient cannot login via admin portal
        res_bad = self.client.post("/api/auth/admin/login/", {"email": "ananya@example.com", "password": "StrongPassword123!"}, format="json")
        self.assertEqual(res_bad.status_code, status.HTTP_401_UNAUTHORIZED)

        # Patient cannot access admin API
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {patient_token}")
        res_admin_api = self.client.get("/api/auth/audit-logs/")
        self.assertEqual(res_admin_api.status_code, status.HTTP_403_FORBIDDEN)

        # Admin login succeeds
        self.client.credentials()
        res_adm = self.client.post("/api/auth/admin/login/", {"email": "admin@medicareplus.org", "password": "AdminPassword123!"}, format="json")
        self.assertEqual(res_adm.status_code, status.HTTP_200_OK)
        admin_token = res_adm.data["tokens"]["access"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_token}")
        res_logs = self.client.get("/api/auth/audit-logs/")
        self.assertEqual(res_logs.status_code, status.HTTP_200_OK)

    def test_invalid_login_rejected(self):
        res = self.client.post("/api/auth/login/", {"email": "nonexistent@example.com", "password": "wrong"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
