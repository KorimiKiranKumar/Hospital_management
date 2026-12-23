"""Deduplicated notification creation service functions."""
from django.db import IntegrityError
from apps.accounts.models import User, UserRole
from .models import Notification


def notify_user(
    recipient: User,
    event_type: str,
    title: str,
    message: str,
    related_appointment_id: int | None = None,
    related_payment_id: int | None = None,
    dedupe_key: str | None = None,
):
    if not recipient or not recipient.is_active:
        return None
    if dedupe_key:
        obj, _ = Notification.objects.get_or_create(
            dedupe_key=dedupe_key,
            defaults={
                "recipient": recipient,
                "event_type": event_type,
                "title": title,
                "message": message,
                "related_appointment_id": related_appointment_id,
                "related_payment_id": related_payment_id,
            },
        )
        return obj
    try:
        return Notification.objects.create(
            recipient=recipient,
            event_type=event_type,
            title=title,
            message=message,
            related_appointment_id=related_appointment_id,
            related_payment_id=related_payment_id,
        )
    except IntegrityError:
        return None


def notify_admins(
    event_type: str,
    title: str,
    message: str,
    related_appointment_id: int | None = None,
    related_payment_id: int | None = None,
    dedupe_key: str | None = None,
):
    admins = User.objects.filter(role=UserRole.ADMIN, is_active=True)
    created = []
    for admin in admins:
        key = f"{dedupe_key}_u{admin.id}" if dedupe_key else None
        n = notify_user(
            recipient=admin,
            event_type=event_type,
            title=title,
            message=message,
            related_appointment_id=related_appointment_id,
            related_payment_id=related_payment_id,
            dedupe_key=key,
        )
        if n:
            created.append(n)
    return created
