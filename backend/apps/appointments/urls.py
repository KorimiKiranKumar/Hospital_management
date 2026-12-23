from django.urls import path
from . import views

app_name = "appointments"

urlpatterns = [
    path("calculate-fee/", views.CalculateFeeView.as_view(), name="calculate-fee"),
    path("my/", views.MyAppointmentsView.as_view(), name="my-appointments"),
    path("history/", views.MyAppointmentHistoryView.as_view(), name="my-history"),
    path("emergency/", views.EmergencyAppointmentListView.as_view(), name="emergency-list"),
    path("", views.AppointmentListCreateView.as_view(), name="list-create"),
    path("<int:pk>/", views.AppointmentDetailView.as_view(), name="detail"),
    path("<int:pk>/cancel/", views.AppointmentCancelView.as_view(), name="cancel"),
    path("<int:pk>/confirm/", views.AppointmentConfirmView.as_view(), name="confirm"),
    path("<int:pk>/reject/", views.AppointmentRejectView.as_view(), name="reject"),
    path("<int:pk>/complete/", views.AppointmentCompleteView.as_view(), name="complete"),
    path("<int:pk>/reschedule/", views.AppointmentRescheduleView.as_view(), name="reschedule"),
]
