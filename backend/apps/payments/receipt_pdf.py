"""PDF Receipt generation helper using PyMuPDF (fitz)."""
import pymupdf as fitz
from apps.hospital.models import HospitalInfo


def generate_receipt_pdf_bytes(payment) -> bytes:
    """Render a crisp, print-ready clinical payment receipt PDF."""
    hospital = HospitalInfo.get_solo()
    appt = payment.appointment
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4

    teal = (8 / 255, 127 / 255, 140 / 255)
    navy = (23 / 255, 43 / 255, 58 / 255)
    muted = (77 / 255, 97 / 255, 113 / 255)
    border = (217 / 255, 229 / 255, 231 / 255)
    bg_light = (243 / 255, 248 / 255, 250 / 255)
    green = (0 / 255, 107 / 255, 84 / 255)

    # Top header banner
    page.draw_rect(fitz.Rect(0, 0, 595, 105), color=teal, fill=teal)
    page.insert_text((45, 46), hospital.name, fontsize=19, fontname="helv", color=(1, 1, 1))
    page.insert_text((45, 66), hospital.tagline, fontsize=10, fontname="helv", color=(0.88, 0.97, 0.98))
    page.insert_text((45, 84), f"{hospital.address}, {hospital.city}, {hospital.state} - {hospital.pin_code}", fontsize=9, fontname="helv", color=(0.9, 0.97, 0.98))
    page.insert_text((415, 46), "PAYMENT RECEIPT", fontsize=13, fontname="helv", color=(1, 1, 1))
    page.insert_text((415, 66), f"Receipt: {payment.receipt_number or 'PENDING'}", fontsize=10, fontname="cour", color=(1, 1, 1))
    page.insert_text((415, 82), f"Status: {payment.get_payment_status_display()}", fontsize=9, fontname="helv", color=(1, 1, 1))

    # Info card
    y = 140
    page.draw_rect(fitz.Rect(45, y, 550, y + 110), color=border, fill=bg_light, width=1)
    page.insert_text((60, y + 24), "Patient & Appointment Details", fontsize=12, fontname="helv", color=navy)
    left_rows = [
        ("Patient Name:", payment.patient.user.full_name),
        ("Patient ID:", payment.patient.patient_code),
        ("Contact:", payment.patient.user.mobile_number),
        ("Appointment ID:", appt.appointment_code),
    ]
    right_rows = [
        ("Speciality:", appt.speciality.name),
        ("Doctor:", appt.doctor.full_name),
        ("Date & Time:", f"{appt.appointment_date} at {appt.appointment_time.strftime('%I:%M %p')}"),
        ("Booking Type:", appt.get_appointment_type_display()),
    ]
    ry = y + 48
    for lbl, val in left_rows:
        page.insert_text((60, ry), lbl, fontsize=9, fontname="helv", color=muted)
        page.insert_text((145, ry), str(val), fontsize=9, fontname="helv", color=navy)
        ry += 16
    ry = y + 48
    for lbl, val in right_rows:
        page.insert_text((310, ry), lbl, fontsize=9, fontname="helv", color=muted)
        page.insert_text((395, ry), str(val), fontsize=9, fontname="helv", color=navy)
        ry += 16

    # Payment breakdown table
    ty = 290
    page.draw_rect(fitz.Rect(45, ty, 550, ty + 28), color=border, fill=bg_light, width=1)
    page.insert_text((60, ty + 18), "Description", fontsize=10, fontname="helv", color=navy)
    page.insert_text((340, ty + 18), "Method", fontsize=10, fontname="helv", color=navy)
    page.insert_text((465, ty + 18), "Amount (INR)", fontsize=10, fontname="helv", color=navy)

    page.draw_rect(fitz.Rect(45, ty + 28, 550, ty + 70), color=border, width=1)
    page.insert_text((60, ty + 53), f"{appt.get_appointment_type_display()} — {appt.speciality.name}", fontsize=10, fontname="helv", color=navy)
    page.insert_text((340, ty + 53), "Offline Reception", fontsize=10, fontname="helv", color=muted)
    page.insert_text((470, ty + 53), f"INR {payment.amount:,.2f}", fontsize=10, fontname="cour", color=navy)

    # Total bar
    page.draw_rect(fitz.Rect(310, ty + 84, 550, ty + 118), color=teal, fill=bg_light, width=1.2)
    page.insert_text((325, ty + 106), "TOTAL AMOUNT:", fontsize=10, fontname="helv", color=navy)
    page.insert_text((445, ty + 106), f"INR {payment.amount:,.2f}", fontsize=11, fontname="cour", color=green if payment.payment_status == "PAID_OFFLINE" else navy)

    # Verification details
    vy = 450
    page.draw_line((45, vy), (550, vy), color=border, width=1)
    page.insert_text((45, vy + 24), "Verification Summary", fontsize=11, fontname="helv", color=navy)
    ver_by = payment.verified_by.full_name if payment.verified_by else "Pending Reception Verification"
    ver_ts = payment.verification_timestamp.strftime("%Y-%m-%d %H:%M %Z") if payment.verification_timestamp else "N/A"
    page.insert_text((45, vy + 46), f"Payment Code: {payment.payment_code}", fontsize=9, fontname="cour", color=muted)
    page.insert_text((45, vy + 64), f"Verified By: {ver_by}", fontsize=9, fontname="helv", color=muted)
    page.insert_text((45, vy + 82), f"Verified At: {ver_ts}", fontsize=9, fontname="helv", color=muted)
    page.insert_text((45, vy + 100), f"Notes: {payment.notes or 'Received at hospital reception counter.'}", fontsize=9, fontname="helv", color=muted)

    # Footer
    page.draw_line((45, 760), (550, 760), color=border, width=1)
    page.insert_text((45, 780), f"Support: {hospital.contact_number} | Emergency (24/7): {hospital.emergency_contact_number} | {hospital.email}", fontsize=8, fontname="helv", color=muted)
    page.insert_text((45, 796), "This is a system-generated offline payment receipt from Medicare Plus Hospital.", fontsize=8, fontname="helv", color=muted)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
