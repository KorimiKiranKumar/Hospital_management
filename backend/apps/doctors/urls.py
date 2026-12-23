from django.urls import path
from . import views

app_name = "doctors"

urlpatterns = [
    path("", views.DoctorListCreateView.as_view(), name="list-create"),
    path("<int:pk>/", views.DoctorDetailView.as_view(), name="detail"),
    path("<int:pk>/status/", views.DoctorStatusToggleView.as_view(), name="status-toggle"),
]
