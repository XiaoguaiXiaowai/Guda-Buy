"""CMS 管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.cms import api_admin as api

urlpatterns = [
    path(
        "admin/cms/sections/",
        api.AdminCmsSectionListCreateView.as_view(),
        name="admin-section-list",
    ),
    path(
        "admin/cms/sections/<str:public_id>/",
        api.AdminCmsSectionDetailView.as_view(),
        name="admin-section-detail",
    ),
    path("admin/cms/pages/", api.AdminCmsPageListCreateView.as_view(), name="admin-page-list"),
    path(
        "admin/cms/pages/<str:public_id>/",
        api.AdminCmsPageDetailView.as_view(),
        name="admin-page-detail",
    ),
    path(
        "admin/cms/pages/<str:public_id>/publish/",
        api.AdminCmsPageStatusView.as_view(),
        name="admin-page-publish",
    ),
    path(
        "admin/cms/banners/",
        api.AdminCmsBannerListCreateView.as_view(),
        name="admin-banner-list",
    ),
    path(
        "admin/cms/banners/<str:public_id>/",
        api.AdminCmsBannerDetailView.as_view(),
        name="admin-banner-detail",
    ),
    path(
        "admin/cms/banners/<str:public_id>/image/",
        api.AdminCmsBannerImageView.as_view(),
        name="admin-banner-image",
    ),
    path(
        "admin/cms/announcements/",
        api.AdminCmsAnnouncementListCreateView.as_view(),
        name="admin-announcement-list",
    ),
    path(
        "admin/cms/announcements/<str:public_id>/",
        api.AdminCmsAnnouncementDetailView.as_view(),
        name="admin-announcement-detail",
    ),
]
