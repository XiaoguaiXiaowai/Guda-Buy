"""评价路由，统一挂载在 /api/v1/；管理端路由见 `urls_admin.py`。"""

from django.urls import path

from apps.reviews import api
from apps.reviews.urls_admin import urlpatterns as admin_urlpatterns

app_name = "reviews"

urlpatterns = [
    path(
        "products/<str:public_id>/reviews/",
        api.ProductReviewListView.as_view(),
        name="product-reviews",
    ),
    path("orders/<str:order_no>/review/", api.OrderReviewView.as_view(), name="order-review"),
    path(
        "reviews/<str:public_id>/images/",
        api.ReviewImageUploadView.as_view(),
        name="review-images",
    ),
]

urlpatterns += admin_urlpatterns
