"""支付管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.payments import api_admin as api

urlpatterns = [
    path("admin/payments/", api.AdminPaymentListView.as_view(), name="admin-list"),
    path(
        "admin/payments/<str:payment_no>/",
        api.AdminPaymentDetailView.as_view(),
        name="admin-detail",
    ),
]
