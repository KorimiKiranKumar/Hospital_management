"""Custom User, JWT Refresh Token, Password Reset Token, and Audit Log models."""
import uuid
import hashlib
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.utils import timezone


class UserRole(models.TextChoices):
    PATIENT = "PATIENT", "Patient"
    ADMIN = "ADMIN", "Admin"


class UserManager(BaseUserManager):
    def create_user(self, email, full_name, mobile_number, password=None, role=UserRole.PATIENT, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")
        if not full_name:
            raise ValueError("Full name is required.")
        email = self.normalize_email(email).lower().strip()
        extra_fields.setdefault("is_active", True)
        # Never allow create_user without explicit admin creation to escalate role
        user = self.model(
            email=email,
            full_name=full_name.strip(),
            mobile_number=mobile_number.strip(),
            role=role,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name="Hospital Administrator", mobile_number="9999999999", password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(
            email=email,
            full_name=full_name,
            mobile_number=mobile_number,
            password=password,
            role=UserRole.ADMIN,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True, max_length=254, db_index=True)
    full_name = models.CharField(max_length=150)
    mobile_number = models.CharField(max_length=20, unique=True, db_index=True)
    role = models.CharField(
        max_length=16,
        choices=UserRole.choices,
        default=UserRole.PATIENT,
        db_index=True,
    )
    designation = models.CharField(max_length=120, blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name", "mobile_number"]

    class Meta:
        db_table = "hms_users"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.email}) [{self.role}]"

    @property
    def is_admin_role(self) -> bool:
        return self.role == UserRole.ADMIN and self.is_active

    @property
    def is_patient_role(self) -> bool:
        return self.role == UserRole.PATIENT and self.is_active


class RefreshTokenRecord(models.Model):
    """Stores issued refresh token JTIs to support rotation and logout revocation."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="refresh_tokens")
    jti = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    is_revoked = models.BooleanField(default=False, db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hms_refresh_tokens"
        ordering = ["-created_at"]

    def revoke(self):
        if not self.is_revoked:
            self.is_revoked = True
            self.revoked_at = timezone.now()
            self.save(update_fields=["is_revoked", "revoked_at"])


class PasswordResetToken(models.Model):
    """Stores SHA-256 hash of single-use password reset token."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="password_reset_tokens")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    is_used = models.BooleanField(default=False, db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "hms_password_reset_tokens"
        ordering = ["-created_at"]

    @staticmethod
    def hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @property
    def is_valid(self) -> bool:
        return not self.is_used and timezone.now() < self.expires_at


class AuditLog(models.Model):
    """Immutable audit trail for administrative and security-sensitive actions."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    entity_type = models.CharField(max_length=60, db_index=True)
    entity_id = models.CharField(max_length=64, blank=True, default="")
    description = models.TextField(blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "hms_audit_logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"]),
        ]

    def __str__(self):
        actor_label = self.actor.email if self.actor else "System"
        return f"[{self.created_at:%Y-%m-%d %H:%M}] {actor_label}: {self.action}"
