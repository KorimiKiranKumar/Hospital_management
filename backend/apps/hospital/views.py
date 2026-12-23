from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole, log_audit
from .models import HospitalInfo
from .serializers import HospitalInfoSerializer


class HospitalInfoView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get(self, request):
        info = HospitalInfo.get_solo()
        serializer = HospitalInfoSerializer(info, context={"request": request})
        return Response({"success": True, "hospital": serializer.data})

    def patch(self, request):
        info = HospitalInfo.get_solo()
        serializer = HospitalInfoSerializer(info, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit(
            request.user,
            action="HOSPITAL_SETTINGS_UPDATED",
            entity_type="HospitalInfo",
            entity_id=str(info.id),
            description="Updated hospital identity, contact, or fee settings.",
            request=request,
        )
        return Response({"success": True, "message": "Hospital information updated.", "hospital": serializer.data})

    def put(self, request):
        return self.patch(request)


class HospitalFeesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        info = HospitalInfo.get_solo()
        return Response(
            {
                "success": True,
                "fees": {
                    "advance_appointment_fee": float(info.advance_appointment_fee),
                    "emergency_appointment_fee": float(info.emergency_appointment_fee),
                    "advance_min_days": info.advance_min_days,
                    "currency": "INR",
                    "currency_symbol": "₹",
                    "payment_method": "OFFLINE",
                    "payment_method_label": "Offline payment at hospital reception",
                    "timezone": info.timezone_name,
                },
            }
        )
