from django.urls import path
from . import views

app_name = "specialities"

urlpatterns = [
    path("", views.SpecialityListView.as_view(), name="list"),
    path("<str:lookup>/", views.SpecialityDetailUpdateView.as_view(), name="detail-update"),
]
