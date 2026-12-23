"""Real-time slot availability calculation service."""
import datetime
from django.utils import timezone
from .models import DoctorSchedule, DoctorLeave, TimeSlotOverride


def _generate_slots_range(start_time: datetime.time, end_time: datetime.time, duration_minutes: int) -> list[datetime.time]:
    slots = []
    dummy = datetime.date(2000, 1, 1)
    curr = datetime.datetime.combine(dummy, start_time)
    limit = datetime.datetime.combine(dummy, end_time)
    step = datetime.timedelta(minutes=max(15, duration_minutes))
    while curr + step <= limit:
        slots.append(curr.time().replace(second=0, microsecond=0))
        curr += step
    return slots


def get_doctor_day_slots(doctor, target_date: datetime.date, exclude_appointment_id: int | None = None) -> dict:
    """
    Compute complete slot status for a doctor on target_date.
    Returns dict with is_working_day, on_leave, slots list [{time, label, status, available, reason}].
    """
    from apps.appointments.models import Appointment, ACTIVE_BOOKING_STATUSES

    if not doctor.is_active or not doctor.is_available:
        return {
            "doctor_id": doctor.id,
            "doctor_name": doctor.full_name,
            "speciality": doctor.speciality.slug,
            "date": str(target_date),
            "is_working_day": False,
            "on_leave": False,
            "reason": "Doctor is currently unavailable.",
            "slots": [],
        }

    if not doctor.speciality.is_active:
        return {
            "doctor_id": doctor.id,
            "doctor_name": doctor.full_name,
            "speciality": doctor.speciality.slug,
            "date": str(target_date),
            "is_working_day": False,
            "on_leave": False,
            "reason": f"{doctor.speciality.name} department is currently paused.",
            "slots": [],
        }

    leave = DoctorLeave.objects.filter(
        doctor=doctor,
        is_active=True,
        start_date__lte=target_date,
        end_date__gte=target_date,
    ).first()
    if leave:
        return {
            "doctor_id": doctor.id,
            "doctor_name": doctor.full_name,
            "speciality": doctor.speciality.slug,
            "date": str(target_date),
            "is_working_day": False,
            "on_leave": True,
            "reason": leave.reason or "Doctor is on scheduled leave.",
            "slots": [],
        }

    weekday = target_date.weekday()
    schedule = DoctorSchedule.objects.filter(doctor=doctor, day_of_week=weekday).first()
    if schedule:
        if not schedule.is_working_day:
            return {
                "doctor_id": doctor.id,
                "doctor_name": doctor.full_name,
                "speciality": doctor.speciality.slug,
                "date": str(target_date),
                "is_working_day": False,
                "on_leave": False,
                "reason": "Doctor does not have regular consultation hours on this day.",
                "slots": [],
            }
        base_slots = _generate_slots_range(schedule.start_time, schedule.end_time, schedule.slot_duration_minutes)
    else:
        # Fallback to doctor's default Mon-Sat hours
        if weekday == 6:
            return {
                "doctor_id": doctor.id,
                "doctor_name": doctor.full_name,
                "speciality": doctor.speciality.slug,
                "date": str(target_date),
                "is_working_day": False,
                "on_leave": False,
                "reason": "Closed on Sundays for routine appointments (Emergency 24/7).",
                "slots": [],
            }
        base_slots = _generate_slots_range(doctor.consultation_start_time, doctor.consultation_end_time, 30)

    overrides = {
        ov.slot_time.replace(second=0, microsecond=0): ov
        for ov in TimeSlotOverride.objects.filter(doctor=doctor, date=target_date)
    }

    # Include any extra added (non-blocked) slots
    all_slot_times = set(base_slots)
    for t, ov in overrides.items():
        if not ov.is_blocked:
            all_slot_times.add(t)

    booked_qs = Appointment.objects.filter(
        doctor=doctor,
        appointment_date=target_date,
        booking_status__in=ACTIVE_BOOKING_STATUSES,
    )
    if exclude_appointment_id:
        booked_qs = booked_qs.exclude(pk=exclude_appointment_id)
    booked_times = {t.replace(second=0, microsecond=0) for t in booked_qs.values_list("appointment_time", flat=True)}

    now_local = timezone.localtime()
    is_today = target_date == now_local.date()

    slots = []
    for t in sorted(all_slot_times):
        label = t.strftime("%I:%M %p")
        ov = overrides.get(t)
        if ov and ov.is_blocked:
            slots.append({"time": t.strftime("%H:%M"), "label": label, "status": "BLOCKED", "available": False, "reason": ov.reason or "Blocked by Admin"})
        elif t in booked_times:
            slots.append({"time": t.strftime("%H:%M"), "label": label, "status": "BOOKED", "available": False, "reason": "Already booked"})
        elif is_today and t <= now_local.time():
            slots.append({"time": t.strftime("%H:%M"), "label": label, "status": "PAST", "available": False, "reason": "Slot time has passed"})
        else:
            slots.append({"time": t.strftime("%H:%M"), "label": label, "status": "AVAILABLE", "available": True, "reason": ""})

    return {
        "doctor_id": doctor.id,
        "doctor_name": doctor.full_name,
        "speciality": doctor.speciality.slug,
        "date": str(target_date),
        "is_working_day": True,
        "on_leave": False,
        "reason": "",
        "slots": slots,
    }


def is_slot_bookable(doctor, target_date: datetime.date, slot_time: datetime.time, exclude_appointment_id: int | None = None) -> tuple[bool, str]:
    info = get_doctor_day_slots(doctor, target_date, exclude_appointment_id=exclude_appointment_id)
    if info["on_leave"]:
        return False, info["reason"] or "Doctor is on leave on the selected date."
    if not info["is_working_day"]:
        return False, info["reason"] or "Doctor is not available on the selected date."
    target_str = slot_time.strftime("%H:%M")
    for s in info["slots"]:
        if s["time"] == target_str:
            if s["available"]:
                return True, ""
            return False, f"Selected time slot ({s['label']}) is unavailable: {s['reason']}."
    return False, "Selected time slot is outside the doctor's configured working hours."
