from django.urls import path
from . import views

app_name = "schedules"

urlpatterns = [
    path("available-slots/", views.AvailableSlotsView.as_view(), name="available-slots"),
    path("", views.ScheduleOverviewView.as_view(), name="overview"),
    path("doctor/<int:doctor_id>/working-hours/", views.DoctorWorkingHoursView.as_view(), name="working-hours"),
    path("blocks/", views.TimeSlotOverrideListCreateView.as_view(), name="blocks"),
    path("blocks/<int:pk>/", views.TimeSlotOverrideDeleteView.as_view(), name="blocks-delete"),
    path("leaves/", views.DoctorLeaveListCreateView.as_view(), name="leaves"),
    path("leaves/<int:pk>/", views.DoctorLeaveDeleteView.as_view(), name="leaves-delete"),
]
