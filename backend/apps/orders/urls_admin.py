"""订单管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.orders import api_admin as api

urlpatterns = [
    path("admin/orders/", api.AdminOrderListView.as_view(), name="admin-list"),
    # 批量路径需先于 <order_no> 声明，避免 "batch" 被当作订单号
    path("admin/orders/batch/", api.AdminOrderBatchView.as_view(), name="admin-batch"),
    path("admin/orders/<str:order_no>/", api.AdminOrderDetailView.as_view(), name="admin-detail"),
    path(
        "admin/orders/<str:order_no>/ship/",
        api.AdminOrderShipView.as_view(),
        name="admin-ship",
    ),
    path(
        "admin/orders/<str:order_no>/refund/",
        api.AdminOrderRefundView.as_view(),
        name="admin-refund",
    ),
]
