from rest_framework import serializers
from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "event_type",
            "title",
            "message",
            "related_appointment_id",
            "related_payment_id",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields
