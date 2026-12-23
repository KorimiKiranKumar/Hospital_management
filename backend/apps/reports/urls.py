from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("patients/", views.PatientReportView.as_view(), name="patients"),
    path("appointments/", views.AppointmentReportView.as_view(), name="appointments"),
    path("doctors/", views.DoctorReportView.as_view(), name="doctors"),
    path("emergency/", views.EmergencyReportView.as_view(), name="emergency"),
    path("payments/", views.PaymentReportView.as_view(), name="payments"),
    path("revenue/", views.RevenueReportView.as_view(), name="revenue"),
    path("specialities/", views.SpecialityReportView.as_view(), name="specialities"),
]
