from django.urls import path
from . import views

app_name = "hospital"

urlpatterns = [
    path("", views.HospitalInfoView.as_view(), name="info"),
    path("fees/", views.HospitalFeesView.as_view(), name="fees"),
]
