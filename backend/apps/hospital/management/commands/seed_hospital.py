"""Idempotent seed command for Hospital Info, Cardiology & Physiotherapy, Doctors, Schedules."""
import datetime
import os
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User, UserRole
from apps.hospital.models import HospitalInfo
from apps.specialities.models import Speciality
from apps.doctors.models import Doctor
from apps.schedules.models import DoctorSchedule


class Command(BaseCommand):
    help = "Seed Medicare Plus Hospital initial configuration, Cardiology & Physiotherapy specialities, and specialist doctors."

    def add_arguments(self, parser):
        parser.add_argument("--admin-email", type=str, default=os.getenv("SEED_ADMIN_EMAIL", ""))
        parser.add_argument("--admin-password", type=str, default=os.getenv("SEED_ADMIN_PASSWORD", ""))
        parser.add_argument("--admin-name", type=str, default="Vikram Malhotra")
        parser.add_argument("--admin-mobile", type=str, default="9800000001")

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Singleton Hospital Info
        hospital, created = HospitalInfo.objects.get_or_create(
            pk=1,
            defaults={
                "name": "MEDICARE PLUS HOSPITAL",
                "tagline": "Cardiology & Physiotherapy Care",
                "address": "142 Healthcare Boulevard, Indiranagar",
                "city": "Bengaluru",
                "state": "Karnataka",
                "pin_code": "560038",
                "contact_number": "+91 80 4123 4567",
                "emergency_contact_number": "+91 80 4123 9999",
                "email": "care@medicareplushospital.org",
                "google_maps_url": "https://maps.google.com/?q=12.9716,77.5946",
                "latitude": Decimal("12.971600"),
                "longitude": Decimal("77.594600"),
                "availability_hours": "24 Hours / 7 Days",
                "emergency_availability": "24/7 Emergency Support",
                "advance_appointment_fee": Decimal("500.00"),
                "emergency_appointment_fee": Decimal("1000.00"),
                "advance_min_days": 2,
                "timezone_name": "Asia/Kolkata",
            },
        )
        self.stdout.write(f"HospitalInfo: {'created' if created else 'exists'} ({hospital.name})")

        # 2. ONLY TWO Specialities: Cardiology & Physiotherapy
        cardio, c_new = Speciality.objects.get_or_create(
            slug="cardiology",
            defaults={
                "name": "Cardiology",
                "description": (
                    "Comprehensive cardiac care including preventive heart screenings, ECG, "
                    "echocardiography, hypertension management, and post-cardiac recovery."
                ),
                "working_days": "Monday to Saturday",
                "start_time": datetime.time(9, 0),
                "end_time": datetime.time(13, 0),
                "timings_display": "9:00 AM – 1:00 PM",
                "emergency_available": True,
                "is_active": True,
            },
        )
        physio, p_new = Speciality.objects.get_or_create(
            slug="physiotherapy",
            defaults={
                "name": "Physiotherapy",
                "description": (
                    "Evidence-based orthopedic, sports injury, neurological, spine, and post-surgical "
                    "rehabilitation tailored to restore strength and pain-free mobility."
                ),
                "working_days": "Monday to Saturday",
                "start_time": datetime.time(9, 0),
                "end_time": datetime.time(18, 0),
                "timings_display": "9:00 AM – 6:00 PM",
                "emergency_available": True,
                "is_active": True,
            },
        )
        self.stdout.write(f"Specialities: Cardiology ({'created' if c_new else 'exists'}), Physiotherapy ({'created' if p_new else 'exists'})")

        # 3. Default Doctors (one Cardiology, one Physiotherapy)
        doctors_seed = [
            {
                "doctor_code": "DOC-CARD-001",
                "full_name": "Dr. Rajesh Menon",
                "qualification": "MD, DM (Cardiology)",
                "speciality": cardio,
                "experience_years": 15,
                "mobile_number": "9845011101",
                "email": "rajesh.menon@medicareplushospital.org",
                "consultation_days": "Monday to Saturday",
                "consultation_start_time": datetime.time(9, 0),
                "consultation_end_time": datetime.time(13, 0),
                "timings_label": "Monday to Saturday (9:00 AM – 1:00 PM)",
                "default_image_path": "/static/images/doctor_cardio_portrait.png",
                "bio": "Senior Consultant Interventional Cardiologist specializing in preventive cardiology and heart failure management.",
            },
            {
                "doctor_code": "DOC-PHYS-001",
                "full_name": "Dr. Priya Nair",
                "qualification": "BPT, MPT (Orthopedics)",
                "speciality": physio,
                "experience_years": 11,
                "mobile_number": "9845011102",
                "email": "priya.nair@medicareplushospital.org",
                "consultation_days": "Monday to Saturday",
                "consultation_start_time": datetime.time(9, 0),
                "consultation_end_time": datetime.time(18, 0),
                "timings_label": "Monday to Saturday (9:00 AM – 6:00 PM)",
                "default_image_path": "/static/images/doctor_physio.png",
                "bio": "Lead Orthopedic & Sports Physiotherapist focused on post-operative rehabilitation and chronic back care.",
            },
        ]
        for item in doctors_seed:
            doc, d_new = Doctor.objects.get_or_create(doctor_code=item["doctor_code"], defaults=item)
            if d_new:
                for day in range(0, 6):
                    DoctorSchedule.objects.get_or_create(
                        doctor=doc,
                        day_of_week=day,
                        defaults={
                            "start_time": doc.consultation_start_time,
                            "end_time": doc.consultation_end_time,
                            "slot_duration_minutes": 30,
                            "is_working_day": True,
                        },
                    )
                DoctorSchedule.objects.get_or_create(
                    doctor=doc,
                    day_of_week=6,
                    defaults={
                        "start_time": doc.consultation_start_time,
                        "end_time": doc.consultation_end_time,
                        "slot_duration_minutes": 30,
                        "is_working_day": False,
                    },
                )
            self.stdout.write(f"Doctor: {doc.full_name} ({'created' if d_new else 'exists'})")

        # 4. Optional initial Admin Account (only when passed via flag or env)
        admin_email = options["admin_email"].strip().lower()
        admin_password = options["admin_password"]
        if admin_email and admin_password:
            if not User.objects.filter(email=admin_email).exists():
                User.objects.create_superuser(
                    email=admin_email,
                    full_name=options["admin_name"],
                    mobile_number=options["admin_mobile"],
                    password=admin_password,
                    designation="Chief Hospital Administrator",
                )
                self.stdout.write(self.style.SUCCESS(f"Created admin account: {admin_email}"))
            else:
                self.stdout.write(f"Admin account already exists: {admin_email}")
        else:
            self.stdout.write("No --admin-email/--admin-password supplied; run `python manage.py createsuperuser` or pass flags.")
