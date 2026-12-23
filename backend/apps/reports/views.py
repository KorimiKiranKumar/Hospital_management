"""Dashboard KPIs, analytics aggregations, and multi-format reports."""
import datetime
from decimal import Decimal
from django.db.models import Count, Sum, Q
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsPatientRole
from apps.patients.models import Patient
from apps.doctors.models import Doctor
from apps.specialities.models import Speciality
from apps.appointments.models import Appointment, BookingStatus, AppointmentType, ACTIVE_BOOKING_STATUSES
from apps.payments.models import Payment, PaymentStatus
from apps.notifications.models import Notification
from .exports import export_response


def _apply_date_range(qs, field_name: str, request):
    start_date = request.query_params.get("start_date")
    end_date = request.query_params.get("end_date")
    if start_date:
        qs = qs.filter(**{f"{field_name}__gte": start_date})
    if end_date:
        qs = qs.filter(**{f"{field_name}__lte": end_date})
    return qs


class AdminDashboardView(APIView):
    """Efficient ORM-aggregated admin dashboard statistics and analytics."""
    permission_classes = [IsAdminRole]

    def get(self, request):
        today = timezone.localdate()

        total_patients = Patient.objects.count()
        active_doctors = Doctor.objects.filter(is_active=True).count()
        total_doctors = Doctor.objects.count()

        appt_stats = Appointment.objects.aggregate(
            total=Count("id"),
            today=Count("id", filter=Q(appointment_date=today)),
            pending=Count("id", filter=Q(booking_status=BookingStatus.PENDING)),
            confirmed=Count("id", filter=Q(booking_status=BookingStatus.CONFIRMED)),
            completed=Count("id", filter=Q(booking_status=BookingStatus.COMPLETED)),
            cancelled=Count("id", filter=Q(booking_status=BookingStatus.CANCELLED)),
            rejected=Count("id", filter=Q(booking_status=BookingStatus.REJECTED)),
            emergency=Count("id", filter=Q(appointment_type=AppointmentType.EMERGENCY)),
            emergency_pending=Count(
                "id",
                filter=Q(appointment_type=AppointmentType.EMERGENCY, booking_status=BookingStatus.PENDING),
            ),
            advance=Count("id", filter=Q(appointment_type=AppointmentType.ADVANCE)),
            cardiology=Count("id", filter=Q(speciality__slug="cardiology")),
            physiotherapy=Count("id", filter=Q(speciality__slug="physiotherapy")),
        )

        # STRICT REVENUE RULE: Only verified PAID_OFFLINE payments count toward collected revenue!
        paid_qs = Payment.objects.filter(payment_status=PaymentStatus.PAID_OFFLINE)
        revenue_agg = paid_qs.aggregate(
            total_revenue=Sum("amount"),
            today_revenue=Sum("amount", filter=Q(payment_date__date=today)),
            verified_count=Count("id"),
        )
        unpaid_agg = Payment.objects.filter(
            payment_status=PaymentStatus.UNPAID
        ).exclude(
            appointment__booking_status__in=[BookingStatus.REJECTED, BookingStatus.CANCELLED]
        ).aggregate(unpaid_count=Count("id"), unpaid_amount=Sum("amount"))

        # Monthly appointments (last 6 months)
        six_months_ago = today - datetime.timedelta(days=180)
        monthly_appts = list(
            Appointment.objects.filter(appointment_date__gte=six_months_ago)
            .annotate(month=TruncMonth("appointment_date"))
            .values("month")
            .annotate(count=Count("id"))
            .order_by("month")
        )
        monthly_revenue = list(
            paid_qs.filter(payment_date__date__gte=six_months_ago)
            .annotate(month=TruncMonth("payment_date"))
            .values("month")
            .annotate(revenue=Sum("amount"))
            .order_by("month")
        )
        daily_revenue = list(
            paid_qs.filter(payment_date__date__gte=today - datetime.timedelta(days=14))
            .annotate(day=TruncDate("payment_date"))
            .values("day")
            .annotate(revenue=Sum("amount"))
            .order_by("day")
        )
        weekly_revenue = list(
            paid_qs.filter(payment_date__date__gte=today - datetime.timedelta(days=56))
            .annotate(week=TruncWeek("payment_date"))
            .values("week")
            .annotate(revenue=Sum("amount"))
            .order_by("week")
        )
        patient_growth = list(
            Patient.objects.filter(created_at__date__gte=six_months_ago)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(count=Count("id"))
            .order_by("month")
        )
        doctor_stats = list(
            Doctor.objects.select_related("speciality")
            .annotate(
                total_appointments=Count("appointments"),
                completed=Count("appointments", filter=Q(appointments__booking_status=BookingStatus.COMPLETED)),
                emergency=Count("appointments", filter=Q(appointments__appointment_type=AppointmentType.EMERGENCY)),
                cancelled=Count("appointments", filter=Q(appointments__booking_status=BookingStatus.CANCELLED)),
                verified_revenue=Sum(
                    "appointments__payment__amount",
                    filter=Q(appointments__payment__payment_status=PaymentStatus.PAID_OFFLINE),
                ),
            )
            .values(
                "id",
                "doctor_code",
                "full_name",
                "speciality__name",
                "speciality__slug",
                "total_appointments",
                "completed",
                "emergency",
                "cancelled",
                "verified_revenue",
            )
            .order_by("-total_appointments")
        )
        for d in doctor_stats:
            d["verified_revenue"] = float(d["verified_revenue"] or 0)

        recent_appts = list(
            Appointment.objects.select_related("patient__user", "doctor", "speciality")
            .order_by("-created_at")[:8]
            .values(
                "id",
                "appointment_code",
                "patient__user__full_name",
                "speciality__name",
                "doctor__full_name",
                "appointment_date",
                "appointment_time",
                "appointment_type",
                "booking_status",
                "consultation_fee",
                "payment_status",
            )
        )
        for ra in recent_appts:
            ra["appointment_time"] = ra["appointment_time"].strftime("%I:%M %p") if ra["appointment_time"] else ""
            ra["consultation_fee"] = float(ra["consultation_fee"] or 0)

        unread_notifications = Notification.objects.filter(recipient=request.user, is_read=False).count()

        return Response(
            {
                "success": True,
                "stats": {
                    "total_patients": total_patients,
                    "total_doctors": total_doctors,
                    "active_doctors": active_doctors,
                    "total_appointments": appt_stats["total"],
                    "todays_appointments": appt_stats["today"],
                    "pending_appointments": appt_stats["pending"],
                    "confirmed_appointments": appt_stats["confirmed"],
                    "completed_appointments": appt_stats["completed"],
                    "cancelled_appointments": appt_stats["cancelled"],
                    "rejected_appointments": appt_stats["rejected"],
                    "emergency_appointments": appt_stats["emergency"],
                    "emergency_pending": appt_stats["emergency_pending"],
                    "advance_appointments": appt_stats["advance"],
                    "total_collected_revenue": float(revenue_agg["total_revenue"] or Decimal("0.00")),
                    "todays_collected_revenue": float(revenue_agg["today_revenue"] or Decimal("0.00")),
                    "verified_payments_count": revenue_agg["verified_count"],
                    "unpaid_payments_count": unpaid_agg["unpaid_count"],
                    "unpaid_amount": float(unpaid_agg["unpaid_amount"] or Decimal("0.00")),
                    "unread_notifications": unread_notifications,
                },
                "analytics": {
                    "speciality_split": {
                        "cardiology": appt_stats["cardiology"],
                        "physiotherapy": appt_stats["physiotherapy"],
                    },
                    "type_split": {
                        "emergency": appt_stats["emergency"],
                        "advance": appt_stats["advance"],
                    },
                    "monthly_appointments": [
                        {"month": r["month"].strftime("%Y-%m"), "count": r["count"]} for r in monthly_appts if r["month"]
                    ],
                    "monthly_revenue": [
                        {"month": r["month"].strftime("%Y-%m"), "revenue": float(r["revenue"] or 0)} for r in monthly_revenue if r["month"]
                    ],
                    "daily_revenue": [
                        {"day": str(r["day"]), "revenue": float(r["revenue"] or 0)} for r in daily_revenue if r["day"]
                    ],
                    "weekly_revenue": [
                        {"week": str(r["week"].date()) if hasattr(r["week"], "date") else str(r["week"]), "revenue": float(r["revenue"] or 0)} for r in weekly_revenue if r["week"]
                    ],
                    "patient_growth": [
                        {"month": r["month"].strftime("%Y-%m"), "count": r["count"]} for r in patient_growth if r["month"]
                    ],
                    "doctor_stats": doctor_stats,
                },
                "recent_appointments": recent_appts,
            }
        )


class PatientDashboardView(APIView):
    permission_classes = [IsPatientRole]

    def get(self, request):
        patient = Patient.objects.select_related("user").filter(user=request.user).first()
        if not patient:
            return Response({"success": False, "message": "Patient profile not found."}, status=404)

        appt_agg = patient.appointments.aggregate(
            total=Count("id"),
            upcoming=Count("id", filter=Q(booking_status__in=ACTIVE_BOOKING_STATUSES)),
            completed=Count("id", filter=Q(booking_status=BookingStatus.COMPLETED)),
            cancelled=Count("id", filter=Q(booking_status=BookingStatus.CANCELLED)),
            pending=Count("id", filter=Q(booking_status=BookingStatus.PENDING)),
        )
        pay_agg = patient.payments.aggregate(
            total_paid=Sum("amount", filter=Q(payment_status=PaymentStatus.PAID_OFFLINE)),
            unpaid_count=Count("id", filter=Q(payment_status=PaymentStatus.UNPAID)),
        )
        next_appt = (
            patient.appointments.select_related("doctor", "speciality", "payment")
            .filter(booking_status__in=ACTIVE_BOOKING_STATUSES, appointment_date__gte=timezone.localdate())
            .order_by("appointment_date", "appointment_time")
            .first()
        )
        from apps.appointments.serializers import AppointmentSerializer
        unread = Notification.objects.filter(recipient=request.user, is_read=False).count()

        return Response(
            {
                "success": True,
                "patient": {
                    "id": patient.id,
                    "patient_code": patient.patient_code,
                    "full_name": request.user.full_name,
                    "email": request.user.email,
                    "mobile_number": request.user.mobile_number,
                },
                "stats": {
                    "total_appointments": appt_agg["total"],
                    "upcoming_appointments": appt_agg["upcoming"],
                    "completed_appointments": appt_agg["completed"],
                    "cancelled_appointments": appt_agg["cancelled"],
                    "pending_appointments": appt_agg["pending"],
                    "total_paid_offline": float(pay_agg["total_paid"] or 0),
                    "unpaid_payments": pay_agg["unpaid_count"],
                    "unread_notifications": unread,
                },
                "next_appointment": AppointmentSerializer(next_appt).data if next_appt else None,
            }
        )


class BaseReportView(APIView):
    permission_classes = [IsAdminRole]
    report_type = ""

    def get(self, request):
        export_fmt = request.query_params.get("export") or request.query_params.get("format")
        search = (request.query_params.get("search") or "").strip()

        if self.report_type == "patients":
            qs = Patient.objects.select_related("user").annotate(appts=Count("appointments"))
            qs = _apply_date_range(qs, "created_at__date", request)
            if search:
                qs = qs.filter(Q(patient_code__icontains=search) | Q(user__full_name__icontains=search) | Q(user__mobile_number__icontains=search))
            headers = ["Patient ID", "Full Name", "Gender", "DOB", "Mobile", "Email", "Appointments", "Status", "Registered"]
            rows = [
                [p.patient_code, p.user.full_name, p.gender, str(p.date_of_birth), p.user.mobile_number, p.user.email, p.appts, "Active" if p.user.is_active else "Inactive", p.created_at.strftime("%Y-%m-%d")]
                for p in qs.order_by("-created_at")
            ]
            title = "Medicare Plus Hospital — Patient Report"

        elif self.report_type in ("appointments", "emergency"):
            qs = Appointment.objects.select_related("patient__user", "doctor", "speciality")
            if self.report_type == "emergency":
                qs = qs.filter(appointment_type=AppointmentType.EMERGENCY)
            qs = _apply_date_range(qs, "appointment_date", request)
            if search:
                qs = qs.filter(Q(appointment_code__icontains=search) | Q(patient__user__full_name__icontains=search) | Q(doctor__full_name__icontains=search))
            if request.query_params.get("speciality"):
                qs = qs.filter(speciality__slug=request.query_params["speciality"].lower())
            headers = ["Appt ID", "Patient", "Speciality", "Doctor", "Date", "Time", "Type", "Fee (INR)", "Payment", "Status"]
            rows = [
                [a.appointment_code, a.patient.user.full_name, a.speciality.name, a.doctor.full_name, str(a.appointment_date), a.appointment_time.strftime("%I:%M %p"), a.appointment_type, float(a.consultation_fee), a.payment_status, a.booking_status]
                for a in qs.order_by("-appointment_date", "-appointment_time")
            ]
            title = "Medicare Plus Hospital — Emergency Appointments Report" if self.report_type == "emergency" else "Medicare Plus Hospital — Appointments Report"

        elif self.report_type == "doctors":
            qs = Doctor.objects.select_related("speciality").annotate(
                total_appts=Count("appointments"),
                completed=Count("appointments", filter=Q(appointments__booking_status=BookingStatus.COMPLETED)),
                emergency=Count("appointments", filter=Q(appointments__appointment_type=AppointmentType.EMERGENCY)),
                cancelled=Count("appointments", filter=Q(appointments__booking_status=BookingStatus.CANCELLED)),
                revenue=Sum("appointments__payment__amount", filter=Q(appointments__payment__payment_status=PaymentStatus.PAID_OFFLINE)),
            )
            if search:
                qs = qs.filter(Q(full_name__icontains=search) | Q(doctor_code__icontains=search))
            headers = ["Doctor ID", "Name", "Speciality", "Exp (Yrs)", "Total Appts", "Completed", "Emergency", "Cancelled", "Verified Revenue"]
            rows = [
                [d.doctor_code, d.full_name, d.speciality.name, d.experience_years, d.total_appts, d.completed, d.emergency, d.cancelled, float(d.revenue or 0)]
                for d in qs
            ]
            title = "Medicare Plus Hospital — Doctor Performance Report"

        elif self.report_type == "payments":
            qs = Payment.objects.select_related("appointment__speciality", "patient__user", "verified_by")
            qs = _apply_date_range(qs, "created_at__date", request)
            if request.query_params.get("status"):
                qs = qs.filter(payment_status=request.query_params["status"].upper())
            if search:
                qs = qs.filter(Q(payment_code__icontains=search) | Q(receipt_number__icontains=search) | Q(patient__user__full_name__icontains=search))
            headers = ["Payment ID", "Appt ID", "Patient", "Speciality", "Amount (INR)", "Method", "Status", "Receipt", "Verified By"]
            rows = [
                [p.payment_code, p.appointment.appointment_code, p.patient.user.full_name, p.appointment.speciality.name, float(p.amount), "Offline", p.payment_status, p.receipt_number or "", p.verified_by.full_name if p.verified_by else ""]
                for p in qs.order_by("-created_at")
            ]
            title = "Medicare Plus Hospital — Offline Payments Report"

        elif self.report_type == "revenue":
            # Strictly verified PAID_OFFLINE only!
            qs = Payment.objects.select_related("appointment__speciality", "patient__user").filter(payment_status=PaymentStatus.PAID_OFFLINE)
            qs = _apply_date_range(qs, "payment_date__date", request)
            by_spec = {
                r["appointment__speciality__name"]: float(r["total"] or 0)
                for r in qs.values("appointment__speciality__name").annotate(total=Sum("amount"))
            }
            by_type = {
                r["appointment__appointment_type"]: float(r["total"] or 0)
                for r in qs.values("appointment__appointment_type").annotate(total=Sum("amount"))
            }
            total_rev = float(qs.aggregate(t=Sum("amount"))["t"] or 0)
            headers = ["Receipt", "Payment ID", "Date", "Patient", "Speciality", "Booking Type", "Amount (INR)"]
            rows = [
                [p.receipt_number or "", p.payment_code, p.payment_date.strftime("%Y-%m-%d") if p.payment_date else "", p.patient.user.full_name, p.appointment.speciality.name, p.appointment.appointment_type, float(p.amount)]
                for p in qs.order_by("-payment_date")
            ]
            title = "Medicare Plus Hospital — Verified Revenue Report"
            if export_fmt and export_fmt.lower() in ("csv", "xlsx", "excel", "pdf"):
                return export_response(export_fmt, "revenue_report", title, headers, rows)
            return Response({
                "success": True,
                "report": "revenue",
                "summary": {
                    "total_verified_revenue": total_rev,
                    "by_speciality": by_spec,
                    "by_booking_type": by_type,
                    "verified_count": len(rows),
                },
                "headers": headers,
                "rows": rows,
            })

        elif self.report_type == "specialities":
            qs = Speciality.objects.annotate(
                doctors_count=Count("doctors", filter=Q(doctors__is_active=True), distinct=True),
                total_appts=Count("appointments", distinct=True),
                completed=Count("appointments", filter=Q(appointments__booking_status=BookingStatus.COMPLETED), distinct=True),
                emergency=Count("appointments", filter=Q(appointments__appointment_type=AppointmentType.EMERGENCY), distinct=True),
                revenue=Sum("appointments__payment__amount", filter=Q(appointments__payment__payment_status=PaymentStatus.PAID_OFFLINE)),
            )
            headers = ["Speciality", "Working Days", "Timings", "Active Doctors", "Total Appts", "Completed", "Emergency", "Verified Revenue"]
            rows = [
                [s.name, s.working_days, s.timings_display, s.doctors_count, s.total_appts, s.completed, s.emergency, float(s.revenue or 0)]
                for s in qs
            ]
            title = "Medicare Plus Hospital — Speciality Report"
        else:
            return Response({"success": False, "message": "Unknown report type."}, status=400)

        if export_fmt and export_fmt.lower() in ("csv", "xlsx", "excel", "pdf"):
            return export_response(export_fmt, f"{self.report_type}_report", title, headers, rows)

        # Paginate JSON rows gracefully
        page = max(1, int(request.query_params.get("page", 1)))
        page_size = min(100, max(1, int(request.query_params.get("page_size", 50))))
        total = len(rows)
        start = (page - 1) * page_size
        return Response({
            "success": True,
            "report": self.report_type,
            "title": title,
            "count": total,
            "page": page,
            "page_size": page_size,
            "headers": headers,
            "rows": rows[start : start + page_size],
        })


class PatientReportView(BaseReportView):
    report_type = "patients"


class AppointmentReportView(BaseReportView):
    report_type = "appointments"


class DoctorReportView(BaseReportView):
    report_type = "doctors"


class EmergencyReportView(BaseReportView):
    report_type = "emergency"


class PaymentReportView(BaseReportView):
    report_type = "payments"


class RevenueReportView(BaseReportView):
    report_type = "revenue"


class SpecialityReportView(BaseReportView):
    report_type = "specialities"
