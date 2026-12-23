from django.db.models import Count, Q
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, IsAdminOrOwner, IsPatientRole, log_audit
from .models import Patient
from .serializers import PatientSerializer


class PatientSelfProfileView(APIView):
    permission_classes = [IsPatientRole]

    def get(self, request):
        patient = generics.get_object_or_404(Patient.objects.select_related("user"), user=request.user)
        return Response({"success": True, "patient": PatientSerializer(patient, context={"request": request}).data})

    def patch(self, request):
        patient = generics.get_object_or_404(Patient.objects.select_related("user"), user=request.user)
        serializer = PatientSerializer(patient, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"success": True, "message": "Profile updated successfully.", "patient": serializer.data})


class PatientListView(generics.ListAPIView):
    """Admin-only searchable, filterable, paginated patient directory."""
    permission_classes = [IsAdminRole]
    serializer_class = PatientSerializer

    def get_queryset(self):
        qs = (
            Patient.objects.select_related("user")
            .annotate(appointments_count=Count("appointments"))
            .order_by("-created_at")
        )
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(patient_code__icontains=search)
                | Q(user__full_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(user__mobile_number__icontains=search)
            )
        gender = self.request.query_params.get("gender")
        if gender and gender.upper() in ("MALE", "FEMALE", "OTHER"):
            qs = qs.filter(gender=gender.upper())

        active = self.request.query_params.get("active")
        if active in ("true", "1"):
            qs = qs.filter(user__is_active=True)
        elif active in ("false", "0"):
            qs = qs.filter(user__is_active=False)

        reg_date = self.request.query_params.get("registered_date")
        if reg_date:
            qs = qs.filter(created_at__date=reg_date)

        return qs


class PatientDetailView(generics.RetrieveUpdateAPIView):
    """Admin can view/update any patient; Patient can view/update ONLY their own profile."""
    permission_classes = [IsAuthenticated, IsAdminOrOwner]
    serializer_class = PatientSerializer
    queryset = Patient.objects.select_related("user").annotate(appointments_count=Count("appointments"))

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        self.check_object_permissions(request, instance)
        data = PatientSerializer(instance, context={"request": request}).data

        # Include history summary when admin inspects patient details
        if request.user.role == "ADMIN":
            from apps.appointments.serializers import AppointmentSerializer
            from apps.payments.serializers import PaymentSerializer
            data["appointments"] = AppointmentSerializer(
                instance.appointments.select_related("doctor", "speciality", "patient__user").order_by("-appointment_date", "-appointment_time")[:50],
                many=True,
                context={"request": request},
            ).data
            data["payments"] = PaymentSerializer(
                instance.payments.select_related("appointment", "verified_by").order_by("-created_at")[:50],
                many=True,
                context={"request": request},
            ).data

        return Response({"success": True, "patient": data})

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", True)
        instance = self.get_object()
        self.check_object_permissions(request, instance)
        serializer = self.get_serializer(instance, data=request.data, partial=partial, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        if request.user.role == "ADMIN":
            log_audit(
                request.user,
                action="PATIENT_UPDATED",
                entity_type="Patient",
                entity_id=instance.patient_code,
                description=f"Updated patient profile {instance.user.full_name}.",
                request=request,
            )
        return Response({"success": True, "message": "Patient details updated.", "patient": serializer.data})


class PatientStatusToggleView(APIView):
    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        patient = generics.get_object_or_404(Patient.objects.select_related("user"), pk=pk)
        user = patient.user
        if "is_active" in request.data:
            user.is_active = bool(request.data["is_active"])
        else:
            user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        if not user.is_active:
            from django.utils import timezone
            user.refresh_tokens.filter(is_revoked=False).update(is_revoked=True, revoked_at=timezone.now())
        log_audit(
            request.user,
            action="PATIENT_ACTIVATED" if user.is_active else "PATIENT_DEACTIVATED",
            entity_type="Patient",
            entity_id=patient.patient_code,
            description=f"Set patient {patient.patient_code} active={user.is_active}.",
            request=request,
        )
        return Response(
            {
                "success": True,
                "message": f"Patient account {'activated' if user.is_active else 'deactivated'}.",
                "patient": PatientSerializer(patient, context={"request": request}).data,
            }
        )
