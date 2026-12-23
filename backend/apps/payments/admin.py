from django.contrib import admin
from .models import Payment, PaymentHistory


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("payment_code", "appointment", "patient", "amount", "payment_method", "payment_status", "receipt_number", "verified_by", "payment_date")
    list_filter = ("payment_status", "payment_method")
    search_fields = ("payment_code", "receipt_number", "appointment__appointment_code", "patient__user__full_name")


@admin.register(PaymentHistory)
class PaymentHistoryAdmin(admin.ModelAdmin):
    list_display = ("payment", "previous_status", "new_status", "changed_by", "created_at")
    readonly_fields = ("created_at",)
