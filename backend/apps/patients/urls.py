from django.urls import path
from . import views

app_name = "patients"

urlpatterns = [
    path("me/", views.PatientSelfProfileView.as_view(), name="self-profile"),
    path("", views.PatientListView.as_view(), name="list"),
    path("<int:pk>/", views.PatientDetailView.as_view(), name="detail"),
    path("<int:pk>/status/", views.PatientStatusToggleView.as_view(), name="status-toggle"),
]
