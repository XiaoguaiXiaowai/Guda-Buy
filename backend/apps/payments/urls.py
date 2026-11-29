"""支付路由，统一挂载在 /api/v1/；管理端路由见 `urls_admin.py`。"""

from django.urls import path

from apps.payments import api
from apps.payments.urls_admin import urlpatterns as admin_urlpatterns

app_name = "payments"

urlpatterns = [
    path("payments/callback/", api.PaymentCallbackView.as_view(), name="callback"),
    path(
        "payments/<str:order_no>/mock-pay/",
        api.PaymentMockPayView.as_view(),
        name="mock-pay",
    ),
    path("payments/<str:payment_no>/", api.PaymentDetailView.as_view(), name="detail"),
]

urlpatterns += admin_urlpatterns
