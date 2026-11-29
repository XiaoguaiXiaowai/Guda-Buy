"""CMS 模块路由，统一挂载在 /api/v1/；管理端路由见 `urls_admin.py`。"""

from django.urls import path

from apps.cms import api
from apps.cms.urls_admin import urlpatterns as admin_urlpatterns

app_name = "cms"

urlpatterns = [
    # 前台
    path("cms/pages/<str:slug>/", api.CmsPageView.as_view(), name="page"),
    path("cms/banners/", api.CmsBannerListView.as_view(), name="banner-list"),
    path("cms/announcements/", api.CmsAnnouncementListView.as_view(), name="announcement-list"),
    path("cms/home/", api.CmsHomeView.as_view(), name="home"),
]

urlpatterns += admin_urlpatterns
