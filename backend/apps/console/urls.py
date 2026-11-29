"""管理控制台路由，统一挂载在 /api/v1/。"""

from django.urls import path

from apps.console import api

app_name = "console"

urlpatterns = [
    path("admin/me/", api.ConsoleMeView.as_view(), name="me"),
]
