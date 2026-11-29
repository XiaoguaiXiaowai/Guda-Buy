"""优惠券路由，统一挂载在 /api/v1/；管理端路由见 `urls_admin.py`。"""

from django.urls import path

from apps.coupons import api
from apps.coupons.urls_admin import urlpatterns as admin_urlpatterns

app_name = "coupons"

urlpatterns = [
    path("coupons/available/", api.AvailableCouponListView.as_view(), name="available"),
    path("coupons/<str:public_id>/claim/", api.CouponClaimView.as_view(), name="claim"),
    path("users/me/coupons/", api.MyCouponsView.as_view(), name="my-coupons"),
]

urlpatterns += admin_urlpatterns
