import datetime
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, log_audit
from apps.doctors.models import Doctor
from .models import DoctorSchedule, DoctorLeave, TimeSlotOverride
from .serializers import DoctorScheduleSerializer, DoctorLeaveSerializer, TimeSlotOverrideSerializer
from .services import get_doctor_day_slots


class AvailableSlotsView(APIView):
    """Public endpoint returning live available/booked/blocked slots for a doctor on a given date."""
    permission_classes = [AllowAny]

    def get(self, request):
        doctor_id = request.query_params.get("doctor_id")
        date_str = request.query_params.get("date")
        if not doctor_id or not date_str:
            return Response(
                {"success": False, "message": "Query parameters 'doctor_id' and 'date' (YYYY-MM-DD) are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        doctor = generics.get_object_or_404(Doctor.objects.select_related("speciality"), pk=doctor_id)
        try:
            target_date = datetime.date.fromisoformat(date_str)
        except ValueError:
            return Response({"success": False, "message": "Invalid date format. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

        info = get_doctor_day_slots(doctor, target_date)
        return Response({"success": True, **info})


class ScheduleOverviewView(APIView):
    """Admin daily or weekly overview for all active doctors."""
    permission_classes = [IsAdminRole]

    def get(self, request):
        view_mode = request.query_params.get("view", "daily")
        date_str = request.query_params.get("date")
        try:
            base_date = datetime.date.fromisoformat(date_str) if date_str else timezone.localdate()
        except ValueError:
            return Response({"success": False, "message": "Invalid date format."}, status=status.HTTP_400_BAD_REQUEST)

        doctors = Doctor.objects.select_related("speciality").filter(is_active=True)
        doctor_id = request.query_params.get("doctor_id")
        if doctor_id:
            doctors = doctors.filter(pk=doctor_id)

        if view_mode == "weekly":
            start_week = base_date - datetime.timedelta(days=base_date.weekday())
            days = [start_week + datetime.timedelta(days=i) for i in range(7)]
        else:
            days = [base_date]

        results = []
        for doc in doctors:
            day_data = [get_doctor_day_slots(doc, d) for d in days]
            results.append({
                "doctor_id": doc.id,
                "doctor_code": doc.doctor_code,
                "doctor_name": doc.full_name,
                "speciality": doc.speciality.name,
                "speciality_slug": doc.speciality.slug,
                "is_available": doc.is_available,
                "timings_label": doc.timings_label,
                "days": day_data,
            })

        return Response({"success": True, "view": view_mode, "date": str(base_date), "schedules": results})


class DoctorWorkingHoursView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAdminRole()]

    def get(self, request, doctor_id):
        doctor = generics.get_object_or_404(Doctor, pk=doctor_id)
        qs = DoctorSchedule.objects.filter(doctor=doctor).order_by("day_of_week")
        return Response({"success": True, "doctor_id": doctor.id, "doctor_name": doctor.full_name, "working_hours": DoctorScheduleSerializer(qs, many=True).data})

    def post(self, request, doctor_id):
        doctor = generics.get_object_or_404(Doctor, pk=doctor_id)
        items = request.data.get("working_hours", request.data if isinstance(request.data, list) else [request.data])
        saved = []
        for item in items:
            day = item.get("day_of_week")
            if day is None:
                continue
            obj, _ = DoctorSchedule.objects.update_or_create(
                doctor=doctor,
                day_of_week=int(day),
                defaults={
                    "start_time": item.get("start_time", doctor.consultation_start_time),
                    "end_time": item.get("end_time", doctor.consultation_end_time),
                    "slot_duration_minutes": int(item.get("slot_duration_minutes", 30)),
                    "is_working_day": bool(item.get("is_working_day", True)),
                },
            )
            saved.append(DoctorScheduleSerializer(obj).data)
        log_audit(request.user, "SCHEDULE_UPDATED", "Doctor", doctor.doctor_code, f"Updated working hours for {doctor.full_name}.", request=request)
        return Response({"success": True, "message": "Working hours updated.", "working_hours": saved})


class TimeSlotOverrideListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = TimeSlotOverrideSerializer

    def get_queryset(self):
        qs = TimeSlotOverride.objects.select_related("doctor").all()
        doc_id = self.request.query_params.get("doctor_id")
        if doc_id:
            qs = qs.filter(doctor_id=doc_id)
        date_str = self.request.query_params.get("date")
        if date_str:
            qs = qs.filter(date=date_str)
        return qs

    def create(self, request, *args, **kwargs):
        doctor_id = request.data.get("doctor")
        date_str = request.data.get("date")
        slot_time = request.data.get("slot_time")
        is_blocked = bool(request.data.get("is_blocked", True))
        reason = request.data.get("reason", "")

        doctor = generics.get_object_or_404(Doctor, pk=doctor_id)
        ov, created = TimeSlotOverride.objects.update_or_create(
            doctor=doctor,
            date=date_str,
            slot_time=slot_time,
            defaults={"is_blocked": is_blocked, "reason": reason},
        )
        log_audit(
            request.user,
            "SLOT_BLOCKED" if is_blocked else "SLOT_OPENED",
            "TimeSlotOverride",
            str(ov.id),
            f"{'Blocked' if is_blocked else 'Opened'} {doctor.full_name} slot {date_str} {slot_time}.",
            request=request,
        )
        return Response(
            {"success": True, "message": "Time slot updated.", "override": TimeSlotOverrideSerializer(ov).data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class TimeSlotOverrideDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAdminRole]
    queryset = TimeSlotOverride.objects.all()

    def destroy(self, request, *args, **kwargs):
        ov = self.get_object()
        log_audit(request.user, "SLOT_OVERRIDE_REMOVED", "TimeSlotOverride", str(ov.id), f"Removed override for {ov}.", request=request)
        ov.delete()
        return Response({"success": True, "message": "Slot override removed."})


class DoctorLeaveListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = DoctorLeaveSerializer

    def get_queryset(self):
        qs = DoctorLeave.objects.select_related("doctor").all()
        doc_id = self.request.query_params.get("doctor_id")
        if doc_id:
            qs = qs.filter(doctor_id=doc_id)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        leave = serializer.save()
        log_audit(request.user, "DOCTOR_LEAVE_ADDED", "DoctorLeave", str(leave.id), f"Added leave for {leave.doctor.full_name}.", request=request)
        return Response({"success": True, "message": "Doctor leave added.", "leave": serializer.data}, status=status.HTTP_201_CREATED)


class DoctorLeaveDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAdminRole]
    queryset = DoctorLeave.objects.all()

    def destroy(self, request, *args, **kwargs):
        leave = self.get_object()
        leave.delete()
        return Response({"success": True, "message": "Doctor leave removed."})
