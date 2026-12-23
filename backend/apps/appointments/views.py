"""Appointment booking, fee calculation, cancellation, and admin confirmation workflows."""
import datetime
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsPatientRole, IsAdminOrOwner, log_audit
from apps.accounts.throttles import BookingRateThrottle
from apps.doctors.models import Doctor
from apps.patients.models import Patient
from apps.schedules.services import is_slot_bookable
from apps.payments.models import Payment, PaymentStatus, PaymentHistory
from apps.notifications.services import notify_user, notify_admins
from .models import Appointment, AppointmentType, BookingStatus, ACTIVE_BOOKING_STATUSES
from .serializers import AppointmentSerializer, AppointmentCreateSerializer, AppointmentRescheduleSerializer
from .services import calculate_appointment_fee


class CalculateFeeView(APIView):
    """Public helper endpoint that previews server-calculated fee for a date/type."""
    permission_classes = [AllowAny]

    def get(self, request):
        date_str = request.query_params.get("date")
        appt_type = request.query_params.get("type", AppointmentType.ADVANCE)
        if not date_str:
            return Response(
                {"success": False, "message": "Query parameter 'date' (YYYY-MM-DD) is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            appt_date = datetime.date.fromisoformat(date_str)
        except ValueError:
            return Response({"success": False, "message": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

        info = calculate_appointment_fee(appt_date, appt_type)
        info["consultation_fee"] = float(info["consultation_fee"])
        return Response({"success": True, **info})


class AppointmentListCreateView(generics.ListCreateAPIView):
    serializer_class = AppointmentSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [IsAdminRole()]

    def get_throttles(self):
        if self.request.method == "POST":
            return [BookingRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        qs = Appointment.objects.select_related(
            "patient__user",
            "doctor",
            "speciality",
            "payment",
            "availability_verified_by",
        ).all()

        params = self.request.query_params
        search = params.get("search")
        if search:
            qs = qs.filter(
                Q(appointment_code__icontains=search)
                | Q(patient__user__full_name__icontains=search)
                | Q(patient__user__mobile_number__icontains=search)
                | Q(patient__patient_code__icontains=search)
                | Q(doctor__full_name__icontains=search)
            )
        if params.get("date"):
            qs = qs.filter(appointment_date=params["date"])
        if params.get("speciality"):
            qs = qs.filter(speciality__slug=params["speciality"].strip().lower())
        if params.get("doctor"):
            qs = qs.filter(doctor_id=params["doctor"])
        if params.get("type"):
            qs = qs.filter(appointment_type=params["type"].upper())
        if params.get("payment_status"):
            qs = qs.filter(payment_status=params["payment_status"].upper())
        if params.get("status"):
            qs = qs.filter(booking_status=params["status"].upper())
        if params.get("start_date"):
            qs = qs.filter(appointment_date__gte=params["start_date"])
        if params.get("end_date"):
            qs = qs.filter(appointment_date__lte=params["end_date"])
        return qs

    def create(self, request, *args, **kwargs):
        serializer = AppointmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = request.user
        if user.role == "ADMIN" and data.get("patient_id"):
            patient = generics.get_object_or_404(Patient.objects.select_related("user"), pk=data["patient_id"])
        else:
            patient = generics.get_object_or_404(Patient.objects.select_related("user"), user=user)

        appt_date = data["appointment_date"]
        appt_time = data["appointment_time"]
        requested_type = data["appointment_type"]

        # Calculate exact fee strictly on the backend
        fee_info = calculate_appointment_fee(appt_date, requested_type)
        effective_type = fee_info["effective_type"]
        consultation_fee = fee_info["consultation_fee"]
        pricing_note = fee_info["pricing_note"]

        # Atomic booking with doctor row lock to prevent simultaneous double booking
        try:
            with transaction.atomic():
                doctor = Doctor.objects.select_for_update().select_related("speciality").get(pk=data["doctor"].pk)

                if not doctor.is_active:
                    return Response(
                        {"success": False, "message": "Selected doctor is currently inactive."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if effective_type == AppointmentType.ADVANCE:
                    bookable, reason = is_slot_bookable(doctor, appt_date, appt_time)
                    if not bookable:
                        return Response({"success": False, "message": reason}, status=status.HTTP_400_BAD_REQUEST)
                else:
                    # Emergency requests allow booking even outside routine slots after admin availability check,
                    # but still prevent colliding with an existing active booking on the exact same slot.
                    if appt_date == timezone.localdate() and appt_time < timezone.localtime().time():
                        # Allow emergency request to use next valid time? Keep exact rejection only for past dates.
                        pass

                # Explicit conflict check under lock
                conflict = Appointment.objects.filter(
                    doctor=doctor,
                    appointment_date=appt_date,
                    appointment_time=appt_time,
                    booking_status__in=ACTIVE_BOOKING_STATUSES,
                ).exists()
                if conflict:
                    return Response(
                        {"success": False, "message": "This doctor and time slot is already booked. Please choose another slot."},
                        status=status.HTTP_409_CONFLICT,
                    )

                appointment = Appointment.objects.create(
                    patient=patient,
                    doctor=doctor,
                    speciality=doctor.speciality,
                    appointment_date=appt_date,
                    appointment_time=appt_time,
                    appointment_type=effective_type,
                    requested_type=requested_type,
                    consultation_fee=consultation_fee,
                    pricing_note=pricing_note,
                    payment_status=PaymentStatus.UNPAID,
                    booking_status=BookingStatus.PENDING,
                    patient_notes=data.get("patient_notes", ""),
                )

                # Always create offline UNPAID payment record atomically
                payment = Payment.objects.create(
                    appointment=appointment,
                    patient=patient,
                    amount=consultation_fee,
                    payment_method="OFFLINE",
                    payment_status=PaymentStatus.UNPAID,
                )
                PaymentHistory.objects.create(
                    payment=payment,
                    previous_status="",
                    new_status=PaymentStatus.UNPAID,
                    changed_by=user,
                    note="Offline payment record created upon appointment booking.",
                )

                is_emg = effective_type == AppointmentType.EMERGENCY
                event_type = "EMERGENCY_REQUEST" if is_emg else "APPOINTMENT_REQUEST"
                notify_user(
                    recipient=patient.user,
                    event_type=event_type,
                    title=f"{'Emergency ' if is_emg else ''}Appointment Request Submitted ({appointment.appointment_code})",
                    message=(
                        f"Your request with {doctor.full_name} ({doctor.speciality.name}) on "
                        f"{appt_date} at {appt_time.strftime('%I:%M %p')} is pending confirmation. "
                        f"Fee: ₹{int(consultation_fee)} (Offline at hospital reception)."
                    ),
                    related_appointment_id=appointment.id,
                    related_payment_id=payment.id,
                    dedupe_key=f"apt_created_p_{appointment.id}",
                )
                notify_admins(
                    event_type=event_type,
                    title=f"New {'Emergency ' if is_emg else ''}Appointment Request ({appointment.appointment_code})",
                    message=(
                        f"{patient.user.full_name} requested {doctor.full_name} ({doctor.speciality.name}) "
                        f"for {appt_date} {appt_time.strftime('%I:%M %p')} — Fee ₹{int(consultation_fee)}."
                    ),
                    related_appointment_id=appointment.id,
                    related_payment_id=payment.id,
                    dedupe_key=f"apt_created_a_{appointment.id}",
                )
        except IntegrityError:
            return Response(
                {"success": False, "message": "This time slot was just booked by another patient. Please pick a different slot."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "success": True,
                "message": "Appointment request submitted successfully.",
                "appointment": AppointmentSerializer(appointment, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )


class MyAppointmentsView(generics.ListAPIView):
    """Patient's own upcoming & active appointments."""
    permission_classes = [IsPatientRole]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        qs = Appointment.objects.select_related(
            "patient__user", "doctor", "speciality", "payment", "availability_verified_by"
        ).filter(patient__user=self.request.user)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(booking_status=status_filter.upper())
        active_only = self.request.query_params.get("active")
        if active_only in ("true", "1"):
            qs = qs.filter(booking_status__in=ACTIVE_BOOKING_STATUSES)
        return qs.order_by("-appointment_date", "-appointment_time")


class MyAppointmentHistoryView(generics.ListAPIView):
    """Patient's past/completed/cancelled/rejected appointment history."""
    permission_classes = [IsPatientRole]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        qs = Appointment.objects.select_related(
            "patient__user", "doctor", "speciality", "payment", "availability_verified_by"
        ).filter(patient__user=self.request.user)
        spec = self.request.query_params.get("speciality")
        if spec:
            qs = qs.filter(speciality__slug=spec.strip().lower())
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(booking_status=status_filter.upper())
        else:
            qs = qs.filter(
                booking_status__in=[
                    BookingStatus.COMPLETED,
                    BookingStatus.CANCELLED,
                    BookingStatus.REJECTED,
                ]
            )
        return qs.order_by("-appointment_date", "-appointment_time")


class EmergencyAppointmentListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AppointmentSerializer

    def get_queryset(self):
        qs = Appointment.objects.select_related(
            "patient__user", "doctor", "speciality", "payment", "availability_verified_by"
        ).filter(appointment_type=AppointmentType.EMERGENCY)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(booking_status=status_filter.upper())
        return qs.order_by("-created_at")


class AppointmentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrOwner]
    serializer_class = AppointmentSerializer
    queryset = Appointment.objects.select_related(
        "patient__user", "doctor", "speciality", "payment", "availability_verified_by"
    )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        self.check_object_permissions(request, instance)
        return Response({"success": True, "appointment": AppointmentSerializer(instance, context={"request": request}).data})


class AppointmentCancelView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrOwner]

    def patch(self, request, pk):
        with transaction.atomic():
            appt = Appointment.objects.select_for_update().select_related("patient__user", "doctor").filter(pk=pk).first()
            if not appt:
                return Response({"success": False, "message": "Appointment not found."}, status=status.HTTP_404_NOT_FOUND)
            self.check_object_permissions(request, appt)

            if appt.booking_status in (BookingStatus.COMPLETED, BookingStatus.CANCELLED):
                return Response(
                    {"success": False, "message": f"Cannot cancel an appointment that is already {appt.booking_status.lower()}."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            appt.booking_status = BookingStatus.CANCELLED
            appt.admin_notes = request.data.get("reason", appt.admin_notes)
            appt.save()  # Clears active_slot_key automatically

            notify_user(
                recipient=appt.patient.user,
                event_type="APPOINTMENT_CANCELLATION",
                title=f"Appointment Cancelled ({appt.appointment_code})",
                message=f"Your appointment with {appt.doctor.full_name} on {appt.appointment_date} has been cancelled.",
                related_appointment_id=appt.id,
                dedupe_key=f"apt_cancel_p_{appt.id}_{appt.updated_at.timestamp():.0f}",
            )
            if request.user.role != "ADMIN":
                notify_admins(
                    event_type="APPOINTMENT_CANCELLATION",
                    title=f"Appointment Cancelled ({appt.appointment_code})",
                    message=f"{appt.patient.user.full_name} cancelled appointment {appt.appointment_code}.",
                    related_appointment_id=appt.id,
                    dedupe_key=f"apt_cancel_a_{appt.id}",
                )
            else:
                log_audit(request.user, "APPOINTMENT_CANCELLED", "Appointment", appt.appointment_code, f"Admin cancelled {appt.appointment_code}.", request=request)

        return Response({"success": True, "message": "Appointment cancelled.", "appointment": AppointmentSerializer(appt).data})


class AppointmentConfirmView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        with transaction.atomic():
            appt = Appointment.objects.select_for_update().select_related("patient__user", "doctor", "speciality").filter(pk=pk).first()
            if not appt:
                return Response({"success": False, "message": "Appointment not found."}, status=status.HTTP_404_NOT_FOUND)
            if appt.booking_status in (BookingStatus.CANCELLED, BookingStatus.REJECTED, BookingStatus.COMPLETED):
                return Response(
                    {"success": False, "message": f"Cannot confirm a {appt.booking_status.lower()} appointment."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            # Optionally reassign doctor for emergency requests
            new_doc_id = request.data.get("doctor")
            if new_doc_id and str(new_doc_id) != str(appt.doctor_id):
                new_doc = generics.get_object_or_404(Doctor, pk=new_doc_id)
                if new_doc.speciality_id != appt.speciality_id:
                    return Response({"success": False, "message": "Reassigned doctor must belong to the same speciality."}, status=status.HTTP_400_BAD_REQUEST)
                appt.doctor = new_doc

            appt.booking_status = BookingStatus.CONFIRMED
            appt.availability_verified_by = request.user
            appt.availability_verified_at = timezone.now()
            if "admin_notes" in request.data:
                appt.admin_notes = request.data["admin_notes"]
            appt.save()

            log_audit(request.user, "APPOINTMENT_CONFIRMED", "Appointment", appt.appointment_code, f"Confirmed {appt.appointment_code} with {appt.doctor.full_name}.", request=request)
            notify_user(
                recipient=appt.patient.user,
                event_type="APPOINTMENT_CONFIRMATION",
                title=f"Appointment Confirmed ({appt.appointment_code})",
                message=(
                    f"Confirmed with {appt.doctor.full_name} on {appt.appointment_date} "
                    f"at {appt.appointment_time.strftime('%I:%M %p')}. Pay ₹{int(appt.consultation_fee)} offline at reception."
                ),
                related_appointment_id=appt.id,
                dedupe_key=f"apt_confirm_p_{appt.id}",
            )
        return Response({"success": True, "message": "Appointment confirmed.", "appointment": AppointmentSerializer(appt).data})


class AppointmentRejectView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        with transaction.atomic():
            appt = Appointment.objects.select_for_update().select_related("patient__user", "doctor").filter(pk=pk).first()
            if not appt:
                return Response({"success": False, "message": "Appointment not found."}, status=status.HTTP_404_NOT_FOUND)
            if appt.booking_status in (BookingStatus.COMPLETED, BookingStatus.CANCELLED):
                return Response({"success": False, "message": "Appointment cannot be rejected in its current state."}, status=status.HTTP_400_BAD_REQUEST)
            reason = request.data.get("reason", "Doctor unavailable at requested time.")
            appt.booking_status = BookingStatus.REJECTED
            appt.rejection_reason = reason
            appt.save()

            log_audit(request.user, "APPOINTMENT_REJECTED", "Appointment", appt.appointment_code, f"Rejected {appt.appointment_code}: {reason}", request=request)
            notify_user(
                recipient=appt.patient.user,
                event_type="APPOINTMENT_REJECTION",
                title=f"Appointment Request Declined ({appt.appointment_code})",
                message=f"Your request for {appt.appointment_date} could not be accepted. Reason: {reason}",
                related_appointment_id=appt.id,
                dedupe_key=f"apt_reject_p_{appt.id}",
            )
        return Response({"success": True, "message": "Appointment rejected.", "appointment": AppointmentSerializer(appt).data})


class AppointmentCompleteView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        with transaction.atomic():
            appt = Appointment.objects.select_for_update().select_related("patient__user", "doctor").filter(pk=pk).first()
            if not appt:
                return Response({"success": False, "message": "Appointment not found."}, status=status.HTTP_404_NOT_FOUND)
            if appt.booking_status not in (BookingStatus.CONFIRMED, BookingStatus.RESCHEDULED, BookingStatus.PENDING):
                return Response({"success": False, "message": "Only active appointments can be marked completed."}, status=status.HTTP_400_BAD_REQUEST)
            appt.booking_status = BookingStatus.COMPLETED
            appt.save()
            log_audit(request.user, "APPOINTMENT_COMPLETED", "Appointment", appt.appointment_code, f"Marked {appt.appointment_code} completed.", request=request)
            notify_user(
                recipient=appt.patient.user,
                event_type="APPOINTMENT_COMPLETED",
                title=f"Consultation Completed ({appt.appointment_code})",
                message=f"Thank you for visiting {appt.doctor.full_name}. We wish you good health!",
                related_appointment_id=appt.id,
                dedupe_key=f"apt_complete_p_{appt.id}",
            )
        return Response({"success": True, "message": "Appointment marked as completed.", "appointment": AppointmentSerializer(appt).data})


class AppointmentRescheduleView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        serializer = AppointmentRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_date = serializer.validated_data["appointment_date"]
        new_time = serializer.validated_data["appointment_time"]

        if new_date < timezone.localdate():
            return Response({"success": False, "message": "Cannot reschedule to a past date."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                appt = Appointment.objects.select_for_update().select_related("patient__user", "doctor", "speciality").filter(pk=pk).first()
                if not appt:
                    return Response({"success": False, "message": "Appointment not found."}, status=status.HTTP_404_NOT_FOUND)
                target_doc = serializer.validated_data.get("doctor") or appt.doctor
                if target_doc.speciality_id != appt.speciality_id:
                    return Response({"success": False, "message": "Doctor must belong to the same speciality."}, status=status.HTTP_400_BAD_REQUEST)

                # Lock doctor
                Doctor.objects.select_for_update().get(pk=target_doc.pk)
                conflict = Appointment.objects.filter(
                    doctor=target_doc,
                    appointment_date=new_date,
                    appointment_time=new_time,
                    booking_status__in=ACTIVE_BOOKING_STATUSES,
                ).exclude(pk=appt.pk).exists()
                if conflict:
                    return Response({"success": False, "message": "Target slot is already booked."}, status=status.HTTP_409_CONFLICT)

                appt.doctor = target_doc
                appt.appointment_date = new_date
                appt.appointment_time = new_time
                appt.booking_status = BookingStatus.RESCHEDULED
                appt.admin_notes = serializer.validated_data.get("admin_notes", appt.admin_notes)
                appt.save()

                log_audit(request.user, "APPOINTMENT_RESCHEDULED", "Appointment", appt.appointment_code, f"Rescheduled {appt.appointment_code} to {new_date} {new_time}.", request=request)
                notify_user(
                    recipient=appt.patient.user,
                    event_type="APPOINTMENT_RESCHEDULE",
                    title=f"Appointment Rescheduled ({appt.appointment_code})",
                    message=f"Moved to {new_date} at {new_time.strftime('%I:%M %p')} with {target_doc.full_name}.",
                    related_appointment_id=appt.id,
                    dedupe_key=f"apt_resched_p_{appt.id}_{new_date}_{new_time.strftime('%H%M')}",
                )
        except IntegrityError:
            return Response({"success": False, "message": "Target slot is already reserved."}, status=status.HTTP_409_CONFLICT)

        return Response({"success": True, "message": "Appointment rescheduled.", "appointment": AppointmentSerializer(appt).data})
