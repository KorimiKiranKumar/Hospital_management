from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole, log_audit
from .models import Speciality
from .serializers import SpecialitySerializer


class SpecialityListView(generics.ListAPIView):
    """Public list of ONLY Cardiology and Physiotherapy."""
    permission_classes = [AllowAny]
    serializer_class = SpecialitySerializer
    pagination_class = None

    def get_queryset(self):
        qs = Speciality.objects.filter(slug__in=["cardiology", "physiotherapy"]).prefetch_related("doctors")
        only_active = self.request.query_params.get("active")
        if only_active in ("true", "1"):
            qs = qs.filter(is_active=True)
        return qs.order_by("name")


class SpecialityDetailUpdateView(generics.RetrieveUpdateAPIView):
    serializer_class = SpecialitySerializer
    queryset = Speciality.objects.filter(slug__in=["cardiology", "physiotherapy"]).prefetch_related("doctors")

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAdminRole()]

    def get_object(self):
        lookup = str(self.kwargs.get("lookup", "")).strip().lower()
        qs = self.get_queryset()
        if lookup.isdigit():
            return generics.get_object_or_404(qs, pk=int(lookup))
        return generics.get_object_or_404(qs, slug=lookup)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", True)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit(
            request.user,
            action="SPECIALITY_UPDATED",
            entity_type="Speciality",
            entity_id=instance.slug,
            description=f"Updated speciality settings for {instance.name}.",
            request=request,
        )
        return Response(
            {"success": True, "message": f"{instance.name} settings updated.", "speciality": serializer.data},
            status=status.HTTP_200_OK,
        )
