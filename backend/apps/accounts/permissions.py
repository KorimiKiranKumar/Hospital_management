"""Reusable role-based access control permissions and audit helper."""
from rest_framework.permissions import BasePermission
from .models import UserRole, AuditLog


class IsAdminRole(BasePermission):
    """Allows access ONLY to active authenticated users with ADMIN role."""
    message = "Administrator privileges are required to perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) == UserRole.ADMIN
        )


class IsPatientRole(BasePermission):
    """Allows access ONLY to active authenticated users with PATIENT role."""
    message = "Patient account privileges are required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) == UserRole.PATIENT
        )


class IsAdminOrOwner(BasePermission):
    """Allows ADMIN users full access, or PATIENT users access only to their own object."""
    message = "You do not have permission to access this resource."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.role == UserRole.ADMIN:
            return True
        if hasattr(obj, "user_id") and obj.user_id == user.id:
            return True
        if hasattr(obj, "patient") and getattr(obj.patient, "user_id", None) == user.id:
            return True
        if hasattr(obj, "recipient_id") and obj.recipient_id == user.id:
            return True
        return obj == user


def log_audit(actor, action: str, entity_type: str, entity_id: str = "", description: str = "", request=None, metadata=None):
    ip_address = None
    if request is not None:
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        ip_address = xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR")
    AuditLog.objects.create(
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        description=description,
        ip_address=ip_address,
        metadata=metadata or {},
    )
