"""Server-side appointment fee calculation and booking rule enforcement."""
import datetime
from decimal import Decimal
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.hospital.models import HospitalInfo
from .models import AppointmentType


def calculate_appointment_fee(
    appointment_date: datetime.date,
    requested_type: str = AppointmentType.ADVANCE,
    booking_date: datetime.date | None = None,
) -> dict:
    """
    Calculate consultation fee strictly on the backend using hospital timezone.

    Rules:
    - Past dates are rejected.
    - Emergency appointments ALWAYS cost ₹1,000.
    - Advance appointments booked >= advance_min_days (2 calendar days) before appointment_date cost ₹500.
    - Bookings < 2 calendar days before appointment_date ALWAYS follow the ₹1,000 pricing rule.

    Examples (booking date Dec 23):
    - Dec 25 -> 2 days -> ₹500 (ADVANCE)
    - Dec 24 -> 1 day  -> ₹1,000 (Emergency / short-notice pricing)
    - Dec 23 -> 0 days -> ₹1,000 (Emergency / short-notice pricing)
    """
    today = booking_date or timezone.localdate()
    if appointment_date < today:
        raise ValidationError({"appointment_date": "Cannot book an appointment in the past."})

    info = HospitalInfo.get_solo()
    advance_fee = Decimal(str(info.advance_appointment_fee))
    emergency_fee = Decimal(str(info.emergency_appointment_fee))
    min_days = int(info.advance_min_days or 2)

    days_diff = (appointment_date - today).days
    req_type = (requested_type or AppointmentType.ADVANCE).upper()
    if req_type not in (AppointmentType.ADVANCE, AppointmentType.EMERGENCY):
        raise ValidationError({"appointment_type": "Invalid appointment type. Choose ADVANCE or EMERGENCY."})

    if req_type == AppointmentType.EMERGENCY:
        return {
            "booking_date": str(today),
            "appointment_date": str(appointment_date),
            "days_in_advance": days_diff,
            "requested_type": req_type,
            "effective_type": AppointmentType.EMERGENCY,
            "consultation_fee": emergency_fee,
            "advance_eligible": days_diff >= min_days,
            "pricing_note": f"Emergency appointment consultation fee: ₹{int(emergency_fee)}.",
        }

    # Requested ADVANCE
    if days_diff >= min_days:
        return {
            "booking_date": str(today),
            "appointment_date": str(appointment_date),
            "days_in_advance": days_diff,
            "requested_type": req_type,
            "effective_type": AppointmentType.ADVANCE,
            "consultation_fee": advance_fee,
            "advance_eligible": True,
            "pricing_note": (
                f"Advance booking ({days_diff} calendar days ahead, ≥ {min_days} days required): ₹{int(advance_fee)}."
            ),
        }

    return {
        "booking_date": str(today),
        "appointment_date": str(appointment_date),
        "days_in_advance": days_diff,
        "requested_type": req_type,
        "effective_type": AppointmentType.EMERGENCY,
        "consultation_fee": emergency_fee,
        "advance_eligible": False,
        "pricing_note": (
            f"Booked {days_diff} day(s) ahead (less than {min_days} calendar days required for ₹{int(advance_fee)} advance fee). "
            f"Standard emergency/short-notice fee of ₹{int(emergency_fee)} applies."
        ),
    }
