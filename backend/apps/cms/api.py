"""CMS HTTP 适配层：仅商城端内容接口，管理端见 `api_admin.py`。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cms import selectors
from apps.cms.serializers import (
    CmsAnnouncementPublicSerializer,
    CmsBannerPublicSerializer,
    CmsHomeSerializer,
    CmsPagePublicSerializer,
)


# ---------------------------------------------------------------------------
# 前台
# ---------------------------------------------------------------------------
class CmsPageView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="CMS 页面",
        description="仅返回已发布页面；草稿、下线或不存在均返回 404 CMS_PAGE_NOT_FOUND。",
        responses={200: CmsPagePublicSerializer},
    )
    def get(self, request, slug: str):  # noqa: ARG002
        return Response(selectors.get_page(slug))


class CmsBannerListView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="轮播位",
        description="仅返回启用且处于展示时间窗内的轮播，按权重倒序。",
        parameters=[OpenApiParameter("position", str, description="HOME_TOP / HOME_MIDDLE")],
        responses={200: CmsBannerPublicSerializer(many=True)},
    )
    def get(self, request):
        return Response(selectors.list_banners(request.query_params.get("position") or None))


class CmsAnnouncementListView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="公告列表",
        description="仅返回启用公告，按发布时间倒序，可按 limit 截断。",
        parameters=[OpenApiParameter("limit", int, description="返回条数上限")],
        responses={200: CmsAnnouncementPublicSerializer(many=True)},
    )
    def get(self, request):
        raw_limit = request.query_params.get("limit")
        limit = min(int(raw_limit), 20) if raw_limit and raw_limit.isdigit() else None
        return Response(selectors.list_announcements(limit=limit))


class CmsHomeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="首页聚合",
        description="聚合首页轮播、公告与推荐商品，缓存 5 分钟，任一区块失败不影响其他区块。",
        responses={200: CmsHomeSerializer},
    )
    def get(self, request):  # noqa: ARG002
        return Response(selectors.home_aggregate())
