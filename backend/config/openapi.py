"""OpenAPI 3.0.3 schema generator and Swagger UI view for Medicare Plus HMS."""
from django.http import JsonResponse, HttpResponse
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView


def build_openapi_spec(request):
    base_url = request.build_absolute_uri("/").rstrip("/")
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Medicare Plus Hospital Management System API",
            "version": "1.0.0",
            "description": (
                "Complete REST API for Medicare Plus Hospital (Cardiology & Physiotherapy ONLY). "
                "Supports JWT authentication with separate PATIENT and ADMIN roles, server-side fee calculation "
                "(₹500 Advance ≥2 calendar days ahead, ₹1,000 Emergency / <2 days), atomic double-booking prevention, "
                "offline-only payment verification, and multi-format report exports (CSV, XLSX, PDF)."
            ),
        },
        "servers": [{"url": base_url}],
        "components": {
            "securitySchemes": {
                "BearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
            }
        },
        "security": [{"BearerAuth": []}],
        "tags": [
            {"name": "Auth"},
            {"name": "Hospital"},
            {"name": "Specialities"},
            {"name": "Doctors"},
            {"name": "Patients"},
            {"name": "Schedules"},
            {"name": "Appointments"},
            {"name": "Payments"},
            {"name": "Notifications"},
            {"name": "Dashboard"},
            {"name": "Reports"},
        ],
        "paths": {
            "/api/auth/register/": {"post": {"tags": ["Auth"], "security": [], "summary": "Register a new patient account (role forced to PATIENT)"}},
            "/api/auth/login/": {"post": {"tags": ["Auth"], "security": [], "summary": "Patient login (email or mobile + password)"}},
            "/api/auth/admin/login/": {"post": {"tags": ["Auth"], "security": [], "summary": "Separate Administrator login"}},
            "/api/auth/logout/": {"post": {"tags": ["Auth"], "security": [], "summary": "Revoke refresh token and logout"}},
            "/api/auth/token/refresh/": {"post": {"tags": ["Auth"], "security": [], "summary": "Rotate refresh token and issue new access token"}},
            "/api/auth/forgot-password/": {"post": {"tags": ["Auth"], "security": [], "summary": "Request single-use password reset token"}},
            "/api/auth/reset-password/": {"post": {"tags": ["Auth"], "security": [], "summary": "Reset password using valid token"}},
            "/api/auth/change-password/": {"post": {"tags": ["Auth"], "summary": "Change password for authenticated user"}},
            "/api/auth/me/": {
                "get": {"tags": ["Auth"], "summary": "Get current user summary"},
                "patch": {"tags": ["Auth"], "summary": "Update admin profile / basic user profile"},
            },
            "/api/auth/admins/": {
                "get": {"tags": ["Auth"], "summary": "List administrator accounts (ADMIN)"},
                "post": {"tags": ["Auth"], "summary": "Create administrator account (ADMIN)"},
            },
            "/api/auth/audit-logs/": {"get": {"tags": ["Auth"], "summary": "List immutable security/admin audit logs (ADMIN)"}},
            "/api/hospital/": {
                "get": {"tags": ["Hospital"], "security": [], "summary": "Get public hospital information"},
                "patch": {"tags": ["Hospital"], "summary": "Update hospital information and fees (ADMIN)"},
            },
            "/api/hospital/fees/": {"get": {"tags": ["Hospital"], "security": [], "summary": "Get current appointment fee rules"}},
            "/api/specialities/": {"get": {"tags": ["Specialities"], "security": [], "summary": "List Cardiology and Physiotherapy specialities"}},
            "/api/specialities/{lookup}/": {
                "get": {"tags": ["Specialities"], "security": [], "summary": "Get speciality details and assigned doctors"},
                "patch": {"tags": ["Specialities"], "summary": "Update speciality description, timings, availability (ADMIN)"},
            },
            "/api/doctors/": {
                "get": {"tags": ["Doctors"], "security": [], "summary": "List doctors (filter by speciality, available, search)"},
                "post": {"tags": ["Doctors"], "summary": "Create doctor profile (ADMIN)"},
            },
            "/api/doctors/{id}/": {
                "get": {"tags": ["Doctors"], "security": [], "summary": "Get doctor profile"},
                "patch": {"tags": ["Doctors"], "summary": "Update doctor profile (ADMIN)"},
                "delete": {"tags": ["Doctors"], "summary": "Soft-deactivate doctor (ADMIN)"},
            },
            "/api/doctors/{id}/status/": {"patch": {"tags": ["Doctors"], "summary": "Activate/deactivate or toggle doctor availability (ADMIN)"}},
            "/api/patients/me/": {
                "get": {"tags": ["Patients"], "summary": "Patient views own profile"},
                "patch": {"tags": ["Patients"], "summary": "Patient updates own profile"},
            },
            "/api/patients/": {"get": {"tags": ["Patients"], "summary": "List/search/filter patients with pagination (ADMIN)"}},
            "/api/patients/{id}/": {
                "get": {"tags": ["Patients"], "summary": "Get patient details (ADMIN or owner)"},
                "patch": {"tags": ["Patients"], "summary": "Update patient details (ADMIN or owner)"},
            },
            "/api/patients/{id}/status/": {"patch": {"tags": ["Patients"], "summary": "Activate/deactivate patient account (ADMIN)"}},
            "/api/schedules/available-slots/": {"get": {"tags": ["Schedules"], "security": [], "summary": "Get available/booked/blocked slots for doctor and date"}},
            "/api/schedules/": {"get": {"tags": ["Schedules"], "summary": "Daily/weekly doctor schedule overview (ADMIN)"}},
            "/api/schedules/doctor/{doctor_id}/working-hours/": {
                "get": {"tags": ["Schedules"], "security": [], "summary": "Get doctor working hours"},
                "post": {"tags": ["Schedules"], "summary": "Update doctor working hours (ADMIN)"},
            },
            "/api/schedules/blocks/": {
                "get": {"tags": ["Schedules"], "summary": "List slot overrides/blocks (ADMIN)"},
                "post": {"tags": ["Schedules"], "summary": "Block or open a specific time slot (ADMIN)"},
            },
            "/api/schedules/leaves/": {
                "get": {"tags": ["Schedules"], "summary": "List doctor leaves (ADMIN)"},
                "post": {"tags": ["Schedules"], "summary": "Add doctor leave range (ADMIN)"},
            },
            "/api/appointments/calculate-fee/": {"get": {"tags": ["Appointments"], "security": [], "summary": "Preview server-calculated fee for date & type"}},
            "/api/appointments/": {
                "get": {"tags": ["Appointments"], "summary": "List all appointments with filters (ADMIN)"},
                "post": {"tags": ["Appointments"], "summary": "Book new appointment with atomic slot lock & server-side fee calculation"},
            },
            "/api/appointments/my/": {"get": {"tags": ["Appointments"], "summary": "Patient's own appointments"}},
            "/api/appointments/history/": {"get": {"tags": ["Appointments"], "summary": "Patient's past consultation history"}},
            "/api/appointments/emergency/": {"get": {"tags": ["Appointments"], "summary": "List emergency appointments requiring verification (ADMIN)"}},
            "/api/appointments/{id}/": {"get": {"tags": ["Appointments"], "summary": "Get appointment details (ADMIN or owner)"}},
            "/api/appointments/{id}/cancel/": {"patch": {"tags": ["Appointments"], "summary": "Cancel appointment and release slot lock"}},
            "/api/appointments/{id}/confirm/": {"patch": {"tags": ["Appointments"], "summary": "Confirm appointment after availability check (ADMIN)"}},
            "/api/appointments/{id}/reject/": {"patch": {"tags": ["Appointments"], "summary": "Reject appointment request (ADMIN)"}},
            "/api/appointments/{id}/complete/": {"patch": {"tags": ["Appointments"], "summary": "Mark appointment completed (ADMIN)"}},
            "/api/appointments/{id}/reschedule/": {"patch": {"tags": ["Appointments"], "summary": "Reschedule appointment atomically (ADMIN)"}},
            "/api/payments/my/": {"get": {"tags": ["Payments"], "summary": "Patient's own payment history & statuses"}},
            "/api/payments/": {"get": {"tags": ["Payments"], "summary": "List all offline payments (ADMIN)"}},
            "/api/payments/{id}/": {"get": {"tags": ["Payments"], "summary": "Get payment details & history (ADMIN or owner)"}},
            "/api/payments/{id}/verify/": {"post": {"tags": ["Payments"], "summary": "Verify offline payment and issue receipt (ADMIN ONLY)"}},
            "/api/payments/{id}/refund/": {"post": {"tags": ["Payments"], "summary": "Mark verified payment refunded (ADMIN ONLY)"}},
            "/api/payments/{id}/receipt/": {"get": {"tags": ["Payments"], "summary": "Get JSON receipt details (ADMIN or owner)"}},
            "/api/payments/{id}/receipt/pdf/": {"get": {"tags": ["Payments"], "summary": "Download PDF receipt (ADMIN or owner)"}},
            "/api/payments/export/": {"get": {"tags": ["Payments"], "summary": "Export payments as CSV/XLSX/PDF (ADMIN)"}},
            "/api/notifications/": {"get": {"tags": ["Notifications"], "summary": "List authenticated user's notifications"}},
            "/api/notifications/unread-count/": {"get": {"tags": ["Notifications"], "summary": "Unread notifications count"}},
            "/api/notifications/{id}/read/": {"patch": {"tags": ["Notifications"], "summary": "Mark single notification as read"}},
            "/api/notifications/read-all/": {"patch": {"tags": ["Notifications"], "summary": "Mark all notifications as read"}},
            "/api/dashboard/admin/": {"get": {"tags": ["Dashboard"], "summary": "ORM-aggregated admin KPIs & analytics (ADMIN)"}},
            "/api/dashboard/patient/": {"get": {"tags": ["Dashboard"], "summary": "Authenticated patient dashboard summary"}},
            "/api/reports/patients/": {"get": {"tags": ["Reports"], "summary": "Patient report (JSON / ?export=csv|xlsx|pdf) (ADMIN)"}},
            "/api/reports/appointments/": {"get": {"tags": ["Reports"], "summary": "Appointments report (ADMIN)"}},
            "/api/reports/doctors/": {"get": {"tags": ["Reports"], "summary": "Doctor performance report (ADMIN)"}},
            "/api/reports/emergency/": {"get": {"tags": ["Reports"], "summary": "Emergency appointments report (ADMIN)"}},
            "/api/reports/payments/": {"get": {"tags": ["Reports"], "summary": "Payments report (ADMIN)"}},
            "/api/reports/revenue/": {"get": {"tags": ["Reports"], "summary": "Verified revenue report (ADMIN)"}},
            "/api/reports/specialities/": {"get": {"tags": ["Reports"], "summary": "Speciality-wise report (ADMIN)"}},
        },
    }


class OpenAPISchemaView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return JsonResponse(build_openapi_spec(request))


class SwaggerUIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Medicare Plus HMS — API Documentation</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css" />
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({
      url: '/api/schema/',
      dom_id: '#swagger-ui',
      persistAuthorization: true,
    });
  </script>
</body>
</html>"""
        return HttpResponse(html)
