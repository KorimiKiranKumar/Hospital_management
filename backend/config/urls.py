"""Root URL configuration for Medicare Plus Hospital Management System."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView, RedirectView

from apps.reports.views import AdminDashboardView, PatientDashboardView
from config.openapi import OpenAPISchemaView, SwaggerUIView


def page(template_name: str):
    return TemplateView.as_view(template_name=template_name)


urlpatterns = [
    # Django Built-in Admin
    path("django-admin/", admin.site.urls),
    path("admin/", RedirectView.as_view(url="/admin-panel/login/", permanent=False), name="admin-redirect"),

    # OpenAPI / Swagger Docs
    path("api/schema/", OpenAPISchemaView.as_view(), name="api-schema"),
    path("api/docs/", SwaggerUIView.as_view(), name="api-docs"),

    # REST API Modules
    path("api/auth/", include("apps.accounts.urls")),
    path("api/hospital/", include("apps.hospital.urls")),
    path("api/specialities/", include("apps.specialities.urls")),
    path("api/doctors/", include("apps.doctors.urls")),
    path("api/patients/", include("apps.patients.urls")),
    path("api/schedules/", include("apps.schedules.urls")),
    path("api/appointments/", include("apps.appointments.urls")),
    path("api/payments/", include("apps.payments.urls")),
    path("api/notifications/", include("apps.notifications.urls")),
    path("api/dashboard/admin/", AdminDashboardView.as_view(), name="dashboard-admin"),
    path("api/dashboard/patient/", PatientDashboardView.as_view(), name="dashboard-patient"),
    path("api/reports/", include("apps.reports.urls")),

    # ---------------- Public Website Routes ----------------
    path("", page("pages/public_homepage.html"), name="home"),
    path("login/", page("pages/patient_login.html"), name="patient-login"),
    path("register/", page("pages/patient_registration.html"), name="patient-register"),
    path("forgot-password/", page("pages/forgot_password.html"), name="forgot-password"),

    # ---------------- Patient Portal Routes ----------------
    path("patient/dashboard/", page("pages/patient_dashboard.html"), name="patient-dashboard"),
    path("patient/book-appointment/", page("pages/book_appointment.html"), name="book-appointment"),
    path("patient/appointment-confirmation/", page("pages/appointment_confirmation.html"), name="appointment-confirmation"),
    path("patient/appointments/", page("pages/my_appointments.html"), name="my-appointments"),
    path("patient/history/", page("pages/appointment_history.html"), name="appointment-history"),
    path("patient/payments/", page("pages/payment_details.html"), name="payment-details"),
    path("patient/profile/", page("pages/my_profile.html"), name="my-profile"),
    path("patient/notifications/", page("pages/notifications.html"), name="patient-notifications"),

    # ---------------- Admin Portal Routes ----------------
    path("admin-panel/login/", page("pages/admin_login.html"), name="admin-login"),
    path("admin-panel/dashboard/", page("pages/admin_dashboard.html"), name="admin-dashboard"),
    path("admin-panel/patients/", page("pages/patient_management.html"), name="patient-management"),
    path("admin-panel/patients/details/", page("pages/patient_details.html"), name="patient-details"),
    path("admin-panel/doctors/", page("pages/doctor_management.html"), name="doctor-management"),
    path("admin-panel/doctors/edit/", page("pages/add_edit_doctor.html"), name="add-edit-doctor"),
    path("admin-panel/specialities/", page("pages/speciality_management.html"), name="speciality-management"),
    path("admin-panel/appointments/", page("pages/appointment_management.html"), name="appointment-management"),
    path("admin-panel/appointments/details/", page("pages/appointment_details.html"), name="appointment-details"),
    path("admin-panel/emergency/", page("pages/emergency_appointment_management.html"), name="emergency-management"),
    path("admin-panel/schedules/", page("pages/schedule_management.html"), name="schedule-management"),
    path("admin-panel/payments/", page("pages/payment_management.html"), name="payment-management"),
    path("admin-panel/payments/receipt/", page("pages/payment_receipt.html"), name="payment-receipt"),
    path("admin-panel/revenue/", page("pages/revenue_reports.html"), name="revenue-reports"),
    path("admin-panel/reports/", page("pages/reports_and_analytics.html"), name="reports-analytics"),
    path("admin-panel/notifications/", page("pages/notification_centre.html"), name="notification-centre"),
    path("admin-panel/profile/", page("pages/admin_profile.html"), name="admin-profile"),
    path("admin-panel/settings/", page("pages/admin_settings.html"), name="admin-settings"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
