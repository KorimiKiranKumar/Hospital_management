from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("my/", views.MyPaymentsView.as_view(), name="my-payments"),
    path("export/", views.PaymentExportView.as_view(), name="export"),
    path("", views.PaymentListView.as_view(), name="list"),
    path("<int:pk>/", views.PaymentDetailView.as_view(), name="detail"),
    path("<int:pk>/verify/", views.VerifyOfflinePaymentView.as_view(), name="verify"),
    path("<int:pk>/refund/", views.RefundPaymentView.as_view(), name="refund"),
    path("<int:pk>/receipt/", views.PaymentReceiptView.as_view(), name="receipt"),
    path("<int:pk>/receipt/pdf/", views.PaymentReceiptPdfView.as_view(), name="receipt-pdf"),
]
