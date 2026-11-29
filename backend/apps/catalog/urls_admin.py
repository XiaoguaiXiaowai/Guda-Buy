"""商品管理端路由（路径仍以 admin/ 开头），由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.catalog import api_admin as api

urlpatterns = [
    path(
        "admin/categories/",
        api.AdminCategoryListCreateView.as_view(),
        name="admin-category-list",
    ),
    path(
        "admin/categories/<str:public_id>/",
        api.AdminCategoryDetailView.as_view(),
        name="admin-category-detail",
    ),
    path(
        "admin/products/",
        api.AdminProductListCreateView.as_view(),
        name="admin-product-list",
    ),
    path(
        "admin/products/<str:public_id>/",
        api.AdminProductDetailView.as_view(),
        name="admin-product-detail",
    ),
    path(
        "admin/products/<str:public_id>/publish/",
        api.AdminProductPublishView.as_view(),
        name="admin-product-publish",
    ),
    path(
        "admin/products/<str:public_id>/unpublish/",
        api.AdminProductUnpublishView.as_view(),
        name="admin-product-unpublish",
    ),
    path(
        "admin/products/<str:public_id>/skus/",
        api.AdminSkuListCreateView.as_view(),
        name="admin-sku-list",
    ),
    path(
        "admin/products/<str:public_id>/images/",
        api.AdminProductImageUploadView.as_view(),
        name="admin-product-image-upload",
    ),
    path(
        "admin/products/<str:public_id>/images/<str:image_public_id>/",
        api.AdminProductImageDeleteView.as_view(),
        name="admin-product-image-delete",
    ),
    path("admin/skus/<str:public_id>/", api.AdminSkuDetailView.as_view(), name="admin-sku-detail"),
    path(
        "admin/skus/<str:public_id>/stock/",
        api.AdminSkuStockView.as_view(),
        name="admin-sku-stock",
    ),
]
