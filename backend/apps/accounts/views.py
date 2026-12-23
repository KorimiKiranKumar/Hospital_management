"""Authentication, profile, admin account, and audit log API views."""
import secrets
import datetime
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework import status, generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import issue_token_pair, rotate_refresh_token, revoke_refresh_token
from .models import User, UserRole, PasswordResetToken, AuditLog
from .permissions import IsAdminRole, log_audit
from .throttles import AuthRateThrottle, PasswordResetRateThrottle
from .serializers import (
    UserSummarySerializer,
    PatientRegistrationSerializer,
    LoginSerializer,
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    ResetPasswordSerializer,
    AdminProfileUpdateSerializer,
    AdminCreateSerializer,
    AuditLogSerializer,
    normalize_mobile,
)


def _find_user_by_identifier(identifier: str, role: str | None = None):
    cleaned = identifier.strip()
    qs = User.objects.all()
    if role:
        qs = qs.filter(role=role)
    if "@" in cleaned:
        return qs.filter(email=cleaned.lower()).first()
    try:
        mobile = normalize_mobile(cleaned)
        return qs.filter(Q(mobile_number=mobile) | Q(email=cleaned.lower())).first()
    except Exception:
        return qs.filter(email=cleaned.lower()).first()


class RegisterPatientView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = PatientRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        tokens = issue_token_pair(user, request=request)
        log_audit(
            user,
            action="PATIENT_REGISTERED",
            entity_type="User",
            entity_id=str(user.id),
            description=f"Patient registered: {user.email}",
            request=request,
        )
        return Response(
            {
                "success": True,
                "message": "Patient account registered successfully.",
                "tokens": tokens,
                "user": UserSummarySerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class PatientLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _find_user_by_identifier(serializer.validated_data["identifier"])
        if not user or not user.check_password(serializer.validated_data["password"]):
            return Response(
                {"success": False, "message": "Invalid email/mobile or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {"success": False, "message": "Your account has been deactivated. Contact hospital reception."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if user.role != UserRole.PATIENT:
            return Response(
                {"success": False, "message": "Please use the Administrator Sign In portal for admin accounts."},
                status=status.HTTP_403_FORBIDDEN,
            )
        tokens = issue_token_pair(user, request=request)
        return Response(
            {
                "success": True,
                "message": "Login successful.",
                "tokens": tokens,
                "user": UserSummarySerializer(user).data,
            }
        )


class AdminLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _find_user_by_identifier(serializer.validated_data["identifier"], role=UserRole.ADMIN)
        if not user or not user.check_password(serializer.validated_data["password"]):
            return Response(
                {"success": False, "message": "Invalid administrator credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {"success": False, "message": "Administrator account is deactivated."},
                status=status.HTTP_403_FORBIDDEN,
            )
        tokens = issue_token_pair(user, request=request)
        log_audit(
            user,
            action="ADMIN_LOGIN",
            entity_type="User",
            entity_id=str(user.id),
            description=f"Administrator signed in: {user.email}",
            request=request,
        )
        return Response(
            {
                "success": True,
                "message": "Administrator login successful.",
                "tokens": tokens,
                "user": UserSummarySerializer(user).data,
            }
        )


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raw_refresh = request.data.get("refresh")
        revoked = revoke_refresh_token(raw_refresh) if raw_refresh else False
        return Response(
            {
                "success": True,
                "message": "Logged out successfully." if revoked else "Session cleared.",
            }
        )


class TokenRefreshView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def post(self, request):
        raw_refresh = request.data.get("refresh")
        if not raw_refresh:
            return Response(
                {"success": False, "message": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user, tokens = rotate_refresh_token(raw_refresh, request=request)
        return Response(
            {
                "success": True,
                "tokens": tokens,
                "user": UserSummarySerializer(user).data,
            }
        )


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetRateThrottle]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _find_user_by_identifier(serializer.validated_data["identifier"])

        raw_token = None
        if user and user.is_active:
            raw_token = secrets.token_urlsafe(32)
            ttl = datetime.timedelta(minutes=settings.PASSWORD_RESET_TOKEN_LIFETIME_MINUTES)
            PasswordResetToken.objects.create(
                user=user,
                token_hash=PasswordResetToken.hash_token(raw_token),
                expires_at=timezone.now() + ttl,
            )
            log_audit(
                user,
                action="PASSWORD_RESET_REQUESTED",
                entity_type="User",
                entity_id=str(user.id),
                description=f"Password reset requested for {user.email}",
                request=request,
            )

        payload = {
            "success": True,
            "message": (
                "If an active account matches the provided email or mobile number, "
                "password reset instructions have been generated."
            ),
        }
        # Only expose reset_token in DEBUG mode for local development/testing
        if settings.DEBUG and raw_token:
            payload["debug_reset_token"] = raw_token
        return Response(payload)


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetRateThrottle]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_hash = PasswordResetToken.hash_token(serializer.validated_data["token"])
        record = PasswordResetToken.objects.select_related("user").filter(token_hash=token_hash).first()
        if not record or not record.is_valid:
            return Response(
                {"success": False, "message": "Password reset link/token is invalid or has expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = record.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        record.is_used = True
        record.used_at = timezone.now()
        record.save(update_fields=["is_used", "used_at"])
        # Revoke all active refresh tokens on password reset
        user.refresh_tokens.filter(is_revoked=False).update(is_revoked=True, revoked_at=timezone.now())
        log_audit(
            user,
            action="PASSWORD_RESET_COMPLETED",
            entity_type="User",
            entity_id=str(user.id),
            description=f"Password reset completed for {user.email}",
            request=request,
        )
        return Response({"success": True, "message": "Password has been reset successfully. Please sign in."})


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        # Revoke old refresh tokens and issue fresh tokens
        user.refresh_tokens.filter(is_revoked=False).update(is_revoked=True, revoked_at=timezone.now())
        tokens = issue_token_pair(user, request=request)
        log_audit(
            user,
            action="PASSWORD_CHANGED",
            entity_type="User",
            entity_id=str(user.id),
            description=f"Password changed by {user.email}",
            request=request,
        )
        return Response(
            {
                "success": True,
                "message": "Password updated successfully.",
                "tokens": tokens,
            }
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"success": True, "user": UserSummarySerializer(request.user).data})

    def patch(self, request):
        user = request.user
        if user.role == UserRole.ADMIN:
            serializer = AdminProfileUpdateSerializer(user, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            log_audit(
                user,
                action="ADMIN_PROFILE_UPDATED",
                entity_type="User",
                entity_id=str(user.id),
                description=f"Admin profile updated: {user.email}",
                request=request,
            )
            return Response({"success": True, "message": "Admin profile updated.", "user": UserSummarySerializer(user).data})
        # Patients update via /api/patients/me/
        allowed = {"full_name", "mobile_number"}
        data = {k: v for k, v in request.data.items() if k in allowed}
        serializer = AdminProfileUpdateSerializer(user, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"success": True, "message": "Profile updated.", "user": UserSummarySerializer(user).data})


class AdminAccountListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAdminRole]

    def get_queryset(self):
        return User.objects.filter(role=UserRole.ADMIN).order_by("-created_at")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return AdminCreateSerializer
        return UserSummarySerializer

    def create(self, request, *args, **kwargs):
        serializer = AdminCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        admin_user = serializer.save()
        log_audit(
            request.user,
            action="ADMIN_CREATED",
            entity_type="User",
            entity_id=str(admin_user.id),
            description=f"Created admin account {admin_user.email}",
            request=request,
        )
        return Response(
            {"success": True, "message": "Administrator account created.", "user": UserSummarySerializer(admin_user).data},
            status=status.HTTP_201_CREATED,
        )


class AuditLogListView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor").all()
        action = self.request.query_params.get("action")
        entity_type = self.request.query_params.get("entity_type")
        if action:
            qs = qs.filter(action__icontains=action)
        if entity_type:
            qs = qs.filter(entity_type__iexact=entity_type)
        return qs
