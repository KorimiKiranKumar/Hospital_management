import datetime
from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.models import User, UserRole
from apps.patients.models import Patient
from apps.specialities.models import Speciality
from apps.doctors.models import Doctor
from apps.appointments.models import Appointment
from .models import Payment, PaymentStatus


class PaymentSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser("adm_pay@hsp.org", "Admin", "9200000001", "AdminPass123!")
        self.user = User.objects.create_user("pt_pay@hsp.org", "Patient", "9200000002", "Pass12345!", role=UserRole.PATIENT)
        self.patient = Patient.objects.create(user=self.user, date_of_birth="1995-01-01", gender="FEMALE", address="Addr")
        self.spec = Speciality.objects.create(slug="physiotherapy", name="Physiotherapy", start_time=datetime.time(9, 0), end_time=datetime.time(18, 0))
        self.doc = Doctor.objects.create(full_name="Dr. Physio", qualification="MPT", speciality=self.spec, mobile_number="9200000010", email="phys@hsp.org")
        self.appt = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doc,
            speciality=self.spec,
            appointment_date=datetime.date(2026, 12, 28),
            appointment_time=datetime.time(11, 0),
            appointment_type="ADVANCE",
            consultation_fee=Decimal("500.00"),
        )
        self.payment = Payment.objects.create(appointment=self.appt, patient=self.patient, amount=Decimal("500.00"))

    def test_patient_cannot_verify_own_payment(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.post(f"/api/payments/{self.payment.id}/verify/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_verify_once_and_duplicate_prevented(self):
        self.client.force_authenticate(user=self.admin)
        res1 = self.client.post(f"/api/payments/{self.payment.id}/verify/")
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertEqual(res1.data["payment"]["payment_status"], PaymentStatus.PAID_OFFLINE)
        self.assertIsNotNone(res1.data["payment"]["receipt_number"])

        res2 = self.client.post(f"/api/payments/{self.payment.id}/verify/")
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
