"""商品模块路由，统一挂载在 /api/v1/；管理端路由见 `urls_admin.py`。"""

from django.urls import path

from apps.catalog import api
from apps.catalog.urls_admin import urlpatterns as admin_urlpatterns

app_name = "catalog"

urlpatterns = [
    # 前台
    path("categories/tree/", api.CategoryTreeView.as_view(), name="category-tree"),
    path("products/", api.ProductListView.as_view(), name="product-list"),
    path("products/suggest/", api.ProductSuggestView.as_view(), name="product-suggest"),
    path("products/<str:public_id>/", api.ProductDetailView.as_view(), name="product-detail"),
    path(
        "products/<str:public_id>/related/",
        api.RelatedProductsView.as_view(),
        name="product-related",
    ),
]

urlpatterns += admin_urlpatterns
