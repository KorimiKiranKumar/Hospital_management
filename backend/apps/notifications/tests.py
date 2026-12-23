from django.test import TestCase
from apps.accounts.models import User, UserRole
from .models import Notification
from .services import notify_user


class NotificationTests(TestCase):
    def test_deduplication_prevents_duplicate_notifications(self):
        user = User.objects.create_user("n@example.com", "Notif User", "9000000099", "Pass1234!", role=UserRole.PATIENT)
        notify_user(user, "APPOINTMENT_CONFIRMATION", "Confirmed", "Body", dedupe_key="apt_1_confirm")
        notify_user(user, "APPOINTMENT_CONFIRMATION", "Confirmed", "Body", dedupe_key="apt_1_confirm")
        self.assertEqual(Notification.objects.filter(recipient=user).count(), 1)
