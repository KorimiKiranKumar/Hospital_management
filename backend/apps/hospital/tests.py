from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from .models import HospitalInfo


class HospitalInfoTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        HospitalInfo.get_solo()

    def test_public_can_fetch_hospital_info(self):
        res = self.client.get("/api/hospital/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["hospital"]["availability_hours"], "24 Hours / 7 Days")

    def test_public_cannot_update_hospital_info(self):
        res = self.client.patch("/api/hospital/", {"name": "Hacked"}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
