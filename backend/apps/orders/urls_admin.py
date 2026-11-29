"""订单管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.orders import api_admin as api

urlpatterns = [
    path("admin/orders/", api.AdminOrderListView.as_view(), name="admin-list"),
    path(
        "admin/orders/<str:order_no>/ship/",
        api.AdminOrderShipView.as_view(),
        name="admin-ship",
    ),
]
