"""账号管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.accounts import api_admin as api

urlpatterns = [
    path("admin/users/", api.AdminUserListView.as_view(), name="admin-user-list"),
    path(
        "admin/users/<str:public_id>/",
        api.AdminUserDetailView.as_view(),
        name="admin-user-detail",
    ),
    path(
        "admin/users/<str:public_id>/status/",
        api.AdminUserStatusView.as_view(),
        name="admin-user-status",
    ),
    path(
        "admin/users/<str:public_id>/password-reset/",
        api.AdminUserPasswordResetView.as_view(),
        name="admin-user-password-reset",
    ),
    path(
        "admin/users/<str:public_id>/roles/",
        api.AdminUserRolesView.as_view(),
        name="admin-user-roles",
    ),
    path("admin/roles/", api.AdminRoleListView.as_view(), name="admin-role-list"),
    path(
        "admin/roles/<str:name>/permissions/",
        api.AdminRolePermissionsView.as_view(),
        name="admin-role-permissions",
    ),
]
