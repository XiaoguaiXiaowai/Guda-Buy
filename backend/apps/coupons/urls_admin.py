"""优惠券管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.coupons import api_admin as api

urlpatterns = [
    path("admin/coupons/", api.AdminCouponListCreateView.as_view(), name="admin-list"),
    path(
        "admin/coupons/<str:public_id>/",
        api.AdminCouponDetailView.as_view(),
        name="admin-detail",
    ),
]
