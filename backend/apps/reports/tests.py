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
from apps.payments.models import Payment, PaymentStatus


class DashboardRevenueTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser("adm_rep@hsp.org", "Admin", "9300000001", "AdminPass123!")
        self.u = User.objects.create_user("pt_rep@hsp.org", "Pat", "9300000002", "Pass12345!", role=UserRole.PATIENT)
        self.p = Patient.objects.create(user=self.u, date_of_birth="1995-01-01", gender="MALE", address="Addr")
        self.spec = Speciality.objects.create(slug="cardiology", name="Cardiology")
        self.doc = Doctor.objects.create(full_name="Dr. Cardio", qualification="MD", speciality=self.spec, mobile_number="9300000010", email="cardio@hsp.org")
        self.a1 = Appointment.objects.create(patient=self.p, doctor=self.doc, speciality=self.spec, appointment_date=datetime.date(2026, 12, 28), appointment_time=datetime.time(9, 0), appointment_type="ADVANCE", consultation_fee=Decimal("500.00"))
        self.a2 = Appointment.objects.create(patient=self.p, doctor=self.doc, speciality=self.spec, appointment_date=datetime.date(2026, 12, 29), appointment_time=datetime.time(9, 30), appointment_type="EMERGENCY", consultation_fee=Decimal("1000.00"))
        Payment.objects.create(appointment=self.a1, patient=self.p, amount=Decimal("500.00"), payment_status=PaymentStatus.UNPAID)
        Payment.objects.create(appointment=self.a2, patient=self.p, amount=Decimal("1000.00"), payment_status=PaymentStatus.PAID_OFFLINE, receipt_number="RCP-TEST-1")

    def test_only_verified_payments_count_in_revenue(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.get("/api/dashboard/admin/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["stats"]["total_collected_revenue"], 1000.0)
        self.assertEqual(res.data["stats"]["unpaid_amount"], 500.0)

    def test_patient_blocked_from_admin_dashboard(self):
        self.client.force_authenticate(user=self.u)
        res = self.client.get("/api/dashboard/admin/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
