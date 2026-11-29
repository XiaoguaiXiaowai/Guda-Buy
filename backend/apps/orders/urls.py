"""订单路由，统一挂载在 /api/v1/；管理端路由见 `urls_admin.py`。"""

from django.urls import path

from apps.coupons import api as coupon_api
from apps.orders import api
from apps.orders.urls_admin import urlpatterns as admin_urlpatterns

app_name = "orders"

urlpatterns = [
    path("orders/preview/", api.OrderPreviewView.as_view(), name="preview"),
    path("users/me/orders/summary/", api.OrderSummaryView.as_view(), name="summary"),
    path("orders/", api.OrderListCreateView.as_view(), name="list-create"),
    path("orders/<str:order_no>/", api.OrderDetailView.as_view(), name="detail"),
    path(
        "orders/<str:order_no>/coupons/",
        coupon_api.OrderCouponTrialView.as_view(),
        name="coupons",
    ),
    path("orders/<str:order_no>/cancel/", api.OrderCancelView.as_view(), name="cancel"),
    path("orders/<str:order_no>/confirm/", api.OrderConfirmView.as_view(), name="confirm"),
]

urlpatterns += admin_urlpatterns
