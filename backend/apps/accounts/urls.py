from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("register/", views.RegisterPatientView.as_view(), name="register"),
    path("login/", views.PatientLoginView.as_view(), name="login"),
    path("admin/login/", views.AdminLoginView.as_view(), name="admin-login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("token/refresh/", views.TokenRefreshView.as_view(), name="token-refresh"),
    path("forgot-password/", views.ForgotPasswordView.as_view(), name="forgot-password"),
    path("reset-password/", views.ResetPasswordView.as_view(), name="reset-password"),
    path("change-password/", views.ChangePasswordView.as_view(), name="change-password"),
    path("me/", views.MeView.as_view(), name="me"),
    path("admins/", views.AdminAccountListCreateView.as_view(), name="admin-list-create"),
    path("audit-logs/", views.AuditLogListView.as_view(), name="audit-logs"),
]
