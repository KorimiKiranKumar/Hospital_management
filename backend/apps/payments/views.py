import csv
import io
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsPatientRole, IsAdminOrOwner, log_audit
from apps.hospital.models import HospitalInfo
from apps.notifications.services import notify_user
from .models import Payment, PaymentStatus, PaymentHistory
from .serializers import PaymentSerializer
from .receipt_pdf import generate_receipt_pdf_bytes


class MyPaymentsView(generics.ListAPIView):
    """Patient views ONLY their own payment records."""
    permission_classes = [IsPatientRole]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        return (
            Payment.objects.select_related(
                "appointment__doctor",
                "appointment__speciality",
                "patient__user",
                "verified_by",
            )
            .prefetch_related("history__changed_by")
            .filter(patient__user=self.request.user)
            .order_by("-created_at")
        )


class PaymentListView(generics.ListAPIView):
    """Admin-only list of all offline payments with filtering & search."""
    permission_classes = [IsAdminRole]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        qs = (
            Payment.objects.select_related(
                "appointment__doctor",
                "appointment__speciality",
                "patient__user",
                "verified_by",
            )
            .prefetch_related("history__changed_by")
            .all()
        )
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(payment_status=params["status"].upper())
        if params.get("date"):
            qs = qs.filter(Q(payment_date__date=params["date"]) | Q(created_at__date=params["date"]))
        if params.get("start_date"):
            qs = qs.filter(created_at__date__gte=params["start_date"])
        if params.get("end_date"):
            qs = qs.filter(created_at__date__lte=params["end_date"])
        if params.get("search"):
            s = params["search"]
            qs = qs.filter(
                Q(payment_code__icontains=s)
                | Q(receipt_number__icontains=s)
                | Q(appointment__appointment_code__icontains=s)
                | Q(patient__user__full_name__icontains=s)
                | Q(patient__user__mobile_number__icontains=s)
            )
        return qs.order_by("-created_at")


class PaymentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrOwner]
    serializer_class = PaymentSerializer
    queryset = Payment.objects.select_related(
        "appointment__doctor",
        "appointment__speciality",
        "patient__user",
        "verified_by",
    ).prefetch_related("history__changed_by")

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        self.check_object_permissions(request, instance)
        return Response({"success": True, "payment": PaymentSerializer(instance).data})


class VerifyOfflinePaymentView(APIView):
    """ADMIN ONLY: Verify offline payment received at hospital reception and issue receipt."""
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        with transaction.atomic():
            payment = (
                Payment.objects.select_for_update()
                .select_related("appointment__doctor", "appointment__speciality", "patient__user")
                .filter(pk=pk)
                .first()
            )
            if not payment:
                return Response({"success": False, "message": "Payment record not found."}, status=status.HTTP_404_NOT_FOUND)

            if payment.payment_status == PaymentStatus.PAID_OFFLINE:
                return Response(
                    {"success": False, "message": f"Payment {payment.payment_code} is already verified (Receipt: {payment.receipt_number})."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if payment.appointment.booking_status in ("REJECTED", "CANCELLED"):
                return Response(
                    {"success": False, "message": "Cannot verify payment for a rejected or cancelled appointment."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            prev = payment.payment_status
            now = timezone.now()
            payment.payment_status = PaymentStatus.PAID_OFFLINE
            payment.payment_date = now
            payment.verified_by = request.user
            payment.verification_timestamp = now
            if not payment.receipt_number:
                payment.receipt_number = payment.generate_receipt_number()
            payment.notes = request.data.get("notes", "Verified offline cash/reception payment.")
            payment.save()

            # Sync appointment payment status
            appt = payment.appointment
            appt.payment_status = PaymentStatus.PAID_OFFLINE
            appt.save(update_fields=["payment_status", "updated_at"])

            PaymentHistory.objects.create(
                payment=payment,
                previous_status=prev,
                new_status=PaymentStatus.PAID_OFFLINE,
                changed_by=request.user,
                note=f"Offline payment of ₹{payment.amount} verified. Receipt {payment.receipt_number} issued.",
            )

            log_audit(
                request.user,
                action="PAYMENT_VERIFIED",
                entity_type="Payment",
                entity_id=payment.payment_code,
                description=f"Verified offline payment ₹{payment.amount} for {appt.appointment_code} (Receipt {payment.receipt_number}).",
                request=request,
            )

            notify_user(
                recipient=payment.patient.user,
                event_type="PAYMENT_VERIFICATION",
                title=f"Offline Payment Verified ({payment.receipt_number})",
                message=(
                    f"Your offline payment of ₹{int(payment.amount)} for appointment {appt.appointment_code} "
                    f"has been verified. Receipt number: {payment.receipt_number}."
                ),
                related_appointment_id=appt.id,
                related_payment_id=payment.id,
                dedupe_key=f"pay_verify_p_{payment.id}",
            )

        return Response(
            {
                "success": True,
                "message": f"Payment verified successfully. Receipt {payment.receipt_number} generated.",
                "payment": PaymentSerializer(payment).data,
            }
        )


class RefundPaymentView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        with transaction.atomic():
            payment = Payment.objects.select_for_update().select_related("appointment", "patient__user").filter(pk=pk).first()
            if not payment:
                return Response({"success": False, "message": "Payment record not found."}, status=status.HTTP_404_NOT_FOUND)
            if payment.payment_status != PaymentStatus.PAID_OFFLINE:
                return Response({"success": False, "message": "Only verified paid payments can be refunded."}, status=status.HTTP_400_BAD_REQUEST)
            prev = payment.payment_status
            reason = request.data.get("notes", "Refunded offline at reception.")
            payment.payment_status = PaymentStatus.REFUNDED
            payment.notes = reason
            payment.save()

            payment.appointment.payment_status = PaymentStatus.REFUNDED
            payment.appointment.save(update_fields=["payment_status", "updated_at"])

            PaymentHistory.objects.create(
                payment=payment,
                previous_status=prev,
                new_status=PaymentStatus.REFUNDED,
                changed_by=request.user,
                note=reason,
            )
            log_audit(request.user, "PAYMENT_REFUNDED", "Payment", payment.payment_code, reason, request=request)

        return Response({"success": True, "message": "Payment marked as refunded.", "payment": PaymentSerializer(payment).data})


class PaymentReceiptView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrOwner]

    def get(self, request, pk):
        payment = generics.get_object_or_404(
            Payment.objects.select_related("appointment__doctor", "appointment__speciality", "patient__user", "verified_by"),
            pk=pk,
        )
        self.check_object_permissions(request, payment)
        hospital = HospitalInfo.get_solo()
        return Response(
            {
                "success": True,
                "receipt": {
                    "hospital_name": hospital.name,
                    "hospital_address": f"{hospital.address}, {hospital.city}, {hospital.state} - {hospital.pin_code}",
                    "hospital_phone": hospital.contact_number,
                    "hospital_email": hospital.email,
                    "payment": PaymentSerializer(payment).data,
                },
            }
        )


class PaymentReceiptPdfView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrOwner]

    def get(self, request, pk):
        payment = generics.get_object_or_404(
            Payment.objects.select_related("appointment__doctor", "appointment__speciality", "patient__user", "verified_by"),
            pk=pk,
        )
        self.check_object_permissions(request, payment)
        pdf_bytes = generate_receipt_pdf_bytes(payment)
        filename = f"{payment.receipt_number or payment.payment_code}.pdf"
        resp = HttpResponse(pdf_bytes, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp


class PaymentExportView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        fmt = request.query_params.get("format", "csv").lower()
        qs = Payment.objects.select_related("appointment__speciality", "appointment__doctor", "patient__user", "verified_by").order_by("-created_at")
        if request.query_params.get("status"):
            qs = qs.filter(payment_status=request.query_params["status"].upper())
        if request.query_params.get("start_date"):
            qs = qs.filter(created_at__date__gte=request.query_params["start_date"])
        if request.query_params.get("end_date"):
            qs = qs.filter(created_at__date__lte=request.query_params["end_date"])

        headers = ["Payment ID", "Appointment ID", "Patient", "Speciality", "Type", "Amount (INR)", "Method", "Status", "Receipt Number", "Verified By", "Payment Date"]
        rows = [
            [
                p.payment_code,
                p.appointment.appointment_code,
                p.patient.user.full_name,
                p.appointment.speciality.name,
                p.appointment.appointment_type,
                float(p.amount),
                "Offline",
                p.payment_status,
                p.receipt_number or "",
                p.verified_by.full_name if p.verified_by else "",
                p.payment_date.strftime("%Y-%m-%d %H:%M") if p.payment_date else "",
            ]
            for p in qs
        ]

        if fmt == "xlsx":
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Payments"
            ws.append(headers)
            for r in rows:
                ws.append(r)
            buf = io.BytesIO()
            wb.save(buf)
            buf.seek(0)
            resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            resp["Content-Disposition"] = 'attachment; filename="payments_report.xlsx"'
            return resp

        if fmt == "pdf":
            from apps.reports.exports import build_table_pdf
            pdf_bytes = build_table_pdf("Medicare Plus Hospital — Payment Report", headers, rows)
            resp = HttpResponse(pdf_bytes, content_type="application/pdf")
            resp["Content-Disposition"] = 'attachment; filename="payments_report.pdf"'
            return resp

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="payments_report.csv"'
        return resp
