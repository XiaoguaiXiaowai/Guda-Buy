"""评价管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.reviews import api_admin as api

urlpatterns = [
    path("admin/reviews/", api.AdminReviewListView.as_view(), name="admin-list"),
    path(
        "admin/reviews/<str:public_id>/approve/",
        api.AdminReviewApproveView.as_view(),
        name="admin-approve",
    ),
    path(
        "admin/reviews/<str:public_id>/reject/",
        api.AdminReviewRejectView.as_view(),
        name="admin-reject",
    ),
]
