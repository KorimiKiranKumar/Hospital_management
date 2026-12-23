"""JWT token generation, verification, rotation, and DRF authentication backend."""
import uuid
import datetime
import jwt
from django.conf import settings
from django.utils import timezone
from rest_framework import authentication, exceptions

from .models import User, RefreshTokenRecord


def _get_jwt_secret() -> str:
    return getattr(settings, "JWT_SECRET_KEY", settings.SECRET_KEY)


def _get_jwt_alg() -> str:
    return getattr(settings, "JWT_ALGORITHM", "HS256")


def issue_token_pair(user: User, request=None) -> dict:
    """Issue signed JWT access & refresh token pair and persist refresh JTI."""
    now = timezone.now()
    access_ttl = datetime.timedelta(minutes=settings.JWT_ACCESS_TOKEN_LIFETIME_MINUTES)
    refresh_ttl = datetime.timedelta(days=settings.JWT_REFRESH_TOKEN_LIFETIME_DAYS)

    access_jti = uuid.uuid4().hex
    refresh_jti = uuid.uuid4().hex

    access_payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "token_type": "access",
        "jti": access_jti,
        "iat": int(now.timestamp()),
        "exp": int((now + access_ttl).timestamp()),
    }
    refresh_payload = {
        "sub": str(user.id),
        "role": user.role,
        "token_type": "refresh",
        "jti": refresh_jti,
        "iat": int(now.timestamp()),
        "exp": int((now + refresh_ttl).timestamp()),
    }

    ip_address = None
    user_agent = ""
    if request is not None:
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        ip_address = xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR")
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:255]

    RefreshTokenRecord.objects.create(
        user=user,
        jti=refresh_jti,
        expires_at=now + refresh_ttl,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    secret = _get_jwt_secret()
    alg = _get_jwt_alg()
    return {
        "access": jwt.encode(access_payload, secret, algorithm=alg),
        "refresh": jwt.encode(refresh_payload, secret, algorithm=alg),
        "access_expires_in": int(access_ttl.total_seconds()),
        "refresh_expires_in": int(refresh_ttl.total_seconds()),
    }


def decode_token(raw_token: str, expected_type: str = "access") -> dict:
    try:
        payload = jwt.decode(raw_token, _get_jwt_secret(), algorithms=[_get_jwt_alg()])
    except jwt.ExpiredSignatureError:
        raise exceptions.AuthenticationFailed("Token has expired. Please sign in again.")
    except jwt.InvalidTokenError:
        raise exceptions.AuthenticationFailed("Invalid authentication token.")

    if payload.get("token_type") != expected_type:
        raise exceptions.AuthenticationFailed(f"Invalid token type. Expected '{expected_type}'.")
    return payload


def rotate_refresh_token(raw_refresh: str, request=None) -> tuple[User, dict]:
    """Validate refresh token, revoke old JTI, and issue fresh pair."""
    payload = decode_token(raw_refresh, expected_type="refresh")
    jti = payload.get("jti")
    user_id = payload.get("sub")

    record = RefreshTokenRecord.objects.select_related("user").filter(jti=jti, user_id=user_id).first()
    if not record or record.is_revoked:
        raise exceptions.AuthenticationFailed("Refresh token is invalid or has been revoked.")
    if record.expires_at < timezone.now():
        record.revoke()
        raise exceptions.AuthenticationFailed("Refresh token has expired.")

    user = record.user
    if not user.is_active:
        record.revoke()
        raise exceptions.AuthenticationFailed("User account is deactivated.")

    record.revoke()
    tokens = issue_token_pair(user, request=request)
    return user, tokens


def revoke_refresh_token(raw_refresh: str) -> bool:
    if not raw_refresh:
        return False
    try:
        payload = decode_token(raw_refresh, expected_type="refresh")
    except exceptions.AuthenticationFailed:
        return False
    jti = payload.get("jti")
    record = RefreshTokenRecord.objects.filter(jti=jti).first()
    if record:
        record.revoke()
        return True
    return False


class JWTAuthentication(authentication.BaseAuthentication):
    """DRF authentication class reading Authorization: Bearer <access_token>."""

    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = authentication.get_authorization_header(request).decode("utf-8")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            return None

        raw_token = parts[1].strip()
        payload = decode_token(raw_token, expected_type="access")
        user_id = payload.get("sub")
        if not user_id:
            raise exceptions.AuthenticationFailed("Token missing subject claim.")

        user = User.objects.filter(id=user_id).first()
        if not user:
            raise exceptions.AuthenticationFailed("User account no longer exists.")
        if not user.is_active:
            raise exceptions.AuthenticationFailed("User account has been deactivated.")

        return (user, payload)

    def authenticate_header(self, request):
        return self.keyword
