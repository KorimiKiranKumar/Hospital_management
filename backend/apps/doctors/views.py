import datetime
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, log_audit
from apps.schedules.models import DoctorSchedule
from .models import Doctor
from .serializers import DoctorSerializer


def _ensure_default_schedules(doctor: Doctor):
    """Create Mon-Sat default schedule rows matching doctor's consultation hours."""
    if doctor.schedules.exists():
        return
    for day in range(0, 6):  # Monday(0) to Saturday(5)
        DoctorSchedule.objects.get_or_create(
            doctor=doctor,
            day_of_week=day,
            defaults={
                "start_time": doctor.consultation_start_time or datetime.time(9, 0),
                "end_time": doctor.consultation_end_time or datetime.time(13, 0),
                "slot_duration_minutes": 30,
                "is_working_day": True,
            },
        )
    DoctorSchedule.objects.get_or_create(
        doctor=doctor,
        day_of_week=6,  # Sunday closed for routine appointments
        defaults={
            "start_time": doctor.consultation_start_time or datetime.time(9, 0),
            "end_time": doctor.consultation_end_time or datetime.time(13, 0),
            "slot_duration_minutes": 30,
            "is_working_day": False,
        },
    )


class DoctorListCreateView(generics.ListCreateAPIView):
    serializer_class = DoctorSerializer

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        qs = Doctor.objects.select_related("speciality").all()
        user = self.request.user
        is_admin = bool(user and user.is_authenticated and getattr(user, "role", None) == "ADMIN")
        if not is_admin:
            qs = qs.filter(is_active=True)

        speciality = self.request.query_params.get("speciality")
        if speciality:
            qs = qs.filter(speciality__slug=speciality.strip().lower())

        available = self.request.query_params.get("available")
        if available in ("true", "1"):
            qs = qs.filter(is_available=True, is_active=True)

        active = self.request.query_params.get("active")
        if active in ("true", "1"):
            qs = qs.filter(is_active=True)
        elif active in ("false", "0") and is_admin:
            qs = qs.filter(is_active=False)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(full_name__icontains=search)
                | Q(doctor_code__icontains=search)
                | Q(qualification__icontains=search)
                | Q(email__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        doctor = serializer.save()
        _ensure_default_schedules(doctor)
        log_audit(
            request.user,
            action="DOCTOR_CREATED",
            entity_type="Doctor",
            entity_id=doctor.doctor_code,
            description=f"Added doctor {doctor.full_name} ({doctor.speciality.name}).",
            request=request,
        )
        return Response(
            {"success": True, "message": "Doctor added successfully.", "doctor": DoctorSerializer(doctor, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )


class DoctorDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = DoctorSerializer
    queryset = Doctor.objects.select_related("speciality").all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAdminRole()]

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", True)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial, context={"request": request})
        serializer.is_valid(raise_exception=True)
        doctor = serializer.save()
        log_audit(
            request.user,
            action="DOCTOR_UPDATED",
            entity_type="Doctor",
            entity_id=doctor.doctor_code,
            description=f"Updated doctor profile: {doctor.full_name}.",
            request=request,
        )
        return Response(
            {"success": True, "message": "Doctor profile updated.", "doctor": DoctorSerializer(doctor, context={"request": request}).data}
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.is_active = False
        instance.is_available = False
        instance.save(update_fields=["is_active", "is_available"])
        log_audit(
            request.user,
            action="DOCTOR_DEACTIVATED",
            entity_type="Doctor",
            entity_id=instance.doctor_code,
            description=f"Deactivated doctor {instance.full_name}.",
            request=request,
        )
        return Response({"success": True, "message": f"{instance.full_name} has been deactivated."})


class DoctorStatusToggleView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        doctor = generics.get_object_or_404(Doctor, pk=pk)
        changed = []
        if "is_active" in request.data:
            doctor.is_active = bool(request.data["is_active"])
            changed.append("is_active")
        if "is_available" in request.data:
            doctor.is_available = bool(request.data["is_available"])
            changed.append("is_available")
        if not changed:
            doctor.is_active = not doctor.is_active
            changed.append("is_active")
        doctor.save(update_fields=changed + ["updated_at"])
        action = "DOCTOR_ACTIVATED" if doctor.is_active else "DOCTOR_DEACTIVATED"
        log_audit(
            request.user,
            action=action,
            entity_type="Doctor",
            entity_id=doctor.doctor_code,
            description=f"Updated status for {doctor.full_name}: active={doctor.is_active}, available={doctor.is_available}",
            request=request,
        )
        return Response(
            {
                "success": True,
                "message": f"Doctor status updated ({'Active' if doctor.is_active else 'Inactive'}).",
                "doctor": DoctorSerializer(doctor, context={"request": request}).data,
            }
        )
