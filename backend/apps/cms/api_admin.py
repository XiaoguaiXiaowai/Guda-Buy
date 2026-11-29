"""CMS 管理端 HTTP 适配层（T1.1 / T1.2）。"""

from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cms import selectors, services
from apps.cms.models import CmsPage
from apps.cms.serializers_admin import (
    AdminAnnouncementSerializer,
    AdminBannerSerializer,
    AdminPageSerializer,
    AdminSectionSerializer,
    AnnouncementWriteSerializer,
    BannerImageUploadSerializer,
    BannerWriteSerializer,
    PageStatusSerializer,
    PageWriteSerializer,
    SectionWriteSerializer,
)
from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser

ADMIN_PAGE_PARAMS = [
    OpenApiParameter("status", str, description="DRAFT / PUBLISHED / OFFLINE"),
    OpenApiParameter("section", str, description="栏目 public_id"),
    OpenApiParameter("search", str, description="标题或 slug 关键词"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


class AdminCmsSectionListCreateView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("cms.view_page",), "POST": ("cms.change_page",)}

    @extend_schema(summary="后台栏目列表", responses=AdminSectionSerializer(many=True))
    def get(self, request):  # noqa: ARG002
        return Response(AdminSectionSerializer(selectors.admin_section_queryset(), many=True).data)

    @extend_schema(
        summary="新建栏目",
        request=SectionWriteSerializer,
        responses={201: AdminSectionSerializer},
    )
    def post(self, request):
        serializer = SectionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        section = services.create_section(serializer.validated_data, operator=request.user)
        section.page_count = 0
        return Response(AdminSectionSerializer(section).data, status=status.HTTP_201_CREATED)


class AdminCmsSectionDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PUT": ("cms.change_page",), "DELETE": ("cms.change_page",)}

    @extend_schema(
        summary="更新栏目", request=SectionWriteSerializer, responses=AdminSectionSerializer
    )
    def put(self, request, public_id: str):
        serializer = SectionWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_section(public_id, serializer.validated_data, operator=request.user)
        section = selectors.get_admin_section(public_id)
        return Response(AdminSectionSerializer(section).data)

    @extend_schema(summary="删除栏目", responses={204: OpenApiResponse(description="已删除")})
    def delete(self, request, public_id: str):
        services.delete_section(public_id, operator=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminCmsPageListCreateView(generics.GenericAPIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("cms.view_page",), "POST": ("cms.change_page",)}
    serializer_class = AdminPageSerializer
    queryset = CmsPage.objects.none()

    @extend_schema(
        summary="后台页面列表",
        parameters=ADMIN_PAGE_PARAMS,
        responses=AdminPageSerializer(many=True),
    )
    def get(self, request):
        queryset = selectors.admin_page_queryset(request.query_params)
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @extend_schema(
        summary="新建页面",
        description="新建页面固定为草稿状态，正文经服务端白名单清洗后入库。",
        request=PageWriteSerializer,
        responses={201: AdminPageSerializer},
    )
    def post(self, request):
        serializer = PageWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        page = services.create_page(serializer.validated_data, operator=request.user)
        page = selectors.get_admin_page(page.public_id)
        return Response(AdminPageSerializer(page).data, status=status.HTTP_201_CREATED)


class AdminCmsPageDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {
        "GET": ("cms.view_page",),
        "PUT": ("cms.change_page",),
        "DELETE": ("cms.change_page",),
    }

    @extend_schema(summary="后台页面详情", responses=AdminPageSerializer)
    def get(self, request, public_id: str):  # noqa: ARG002
        return Response(AdminPageSerializer(selectors.get_admin_page(public_id)).data)

    @extend_schema(summary="更新页面", request=PageWriteSerializer, responses=AdminPageSerializer)
    def put(self, request, public_id: str):
        serializer = PageWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_page(public_id, serializer.validated_data, operator=request.user)
        return Response(AdminPageSerializer(selectors.get_admin_page(public_id)).data)

    @extend_schema(summary="删除页面", responses={204: OpenApiResponse(description="已删除")})
    def delete(self, request, public_id: str):
        services.delete_page(public_id, operator=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminCmsPageStatusView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("cms.publish_page",)}

    @extend_schema(
        summary="发布或下线页面",
        description="action=PUBLISH 发布，action=OFFLINE 下线；非法状态流转返回 409。",
        request=PageStatusSerializer,
        responses=AdminPageSerializer,
    )
    def post(self, request, public_id: str):
        serializer = PageStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.change_page_status(
            public_id,
            serializer.validated_data["action"],
            operator=request.user,
            actor=Actor.from_request(request),
        )
        return Response(AdminPageSerializer(selectors.get_admin_page(public_id)).data)


class AdminCmsBannerListCreateView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("cms.view_page",), "POST": ("cms.change_banner",)}

    @extend_schema(
        summary="后台轮播列表",
        parameters=[
            OpenApiParameter("position", str, description="HOME_TOP / HOME_MIDDLE"),
            OpenApiParameter("status", str, description="ENABLED / DISABLED"),
        ],
        responses=AdminBannerSerializer(many=True),
    )
    def get(self, request):
        return Response(
            AdminBannerSerializer(
                selectors.admin_banner_queryset(request.query_params), many=True
            ).data
        )

    @extend_schema(
        summary="新建轮播", request=BannerWriteSerializer, responses={201: AdminBannerSerializer}
    )
    def post(self, request):
        serializer = BannerWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        banner = services.create_banner(serializer.validated_data, operator=request.user)
        return Response(AdminBannerSerializer(banner).data, status=status.HTTP_201_CREATED)


class AdminCmsBannerDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {
        "GET": ("cms.view_page",),
        "PUT": ("cms.change_banner",),
        "DELETE": ("cms.change_banner",),
    }

    @extend_schema(summary="后台轮播详情", responses=AdminBannerSerializer)
    def get(self, request, public_id: str):  # noqa: ARG002
        return Response(AdminBannerSerializer(services.get_banner(public_id)).data)

    @extend_schema(
        summary="更新轮播", request=BannerWriteSerializer, responses=AdminBannerSerializer
    )
    def put(self, request, public_id: str):
        serializer = BannerWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        banner = services.update_banner(public_id, serializer.validated_data, operator=request.user)
        return Response(AdminBannerSerializer(banner).data)

    @extend_schema(summary="删除轮播", responses={204: OpenApiResponse(description="已删除")})
    def delete(self, request, public_id: str):
        services.delete_banner(public_id, operator=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminCmsBannerImageView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("cms.change_banner",)}

    @extend_schema(
        summary="上传轮播图",
        description="白名单 jpg/jpeg/png/webp，最大 5MB，尺寸不超过 4096px；上传后替换旧图。",
        request=BannerImageUploadSerializer,
        responses=AdminBannerSerializer,
    )
    def post(self, request, public_id: str):
        serializer = BannerImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        banner = services.save_banner_image(
            public_id, serializer.validated_data["file"], operator=request.user
        )
        return Response(AdminBannerSerializer(banner).data)


class AdminCmsAnnouncementListCreateView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("cms.view_page",), "POST": ("cms.change_announcement",)}

    @extend_schema(
        summary="后台公告列表",
        parameters=[
            OpenApiParameter("status", str, description="ENABLED / DISABLED"),
            OpenApiParameter("level", str, description="NORMAL / IMPORTANT"),
        ],
        responses=AdminAnnouncementSerializer(many=True),
    )
    def get(self, request):
        return Response(
            AdminAnnouncementSerializer(
                selectors.admin_announcement_queryset(request.query_params), many=True
            ).data
        )

    @extend_schema(
        summary="新建公告",
        request=AnnouncementWriteSerializer,
        responses={201: AdminAnnouncementSerializer},
    )
    def post(self, request):
        serializer = AnnouncementWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        announcement = services.create_announcement(
            serializer.validated_data, operator=request.user
        )
        return Response(
            AdminAnnouncementSerializer(announcement).data, status=status.HTTP_201_CREATED
        )


class AdminCmsAnnouncementDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PUT": ("cms.change_announcement",), "DELETE": ("cms.change_announcement",)}

    @extend_schema(
        summary="更新公告",
        request=AnnouncementWriteSerializer,
        responses=AdminAnnouncementSerializer,
    )
    def put(self, request, public_id: str):
        serializer = AnnouncementWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        announcement = services.update_announcement(
            public_id, serializer.validated_data, operator=request.user
        )
        return Response(AdminAnnouncementSerializer(announcement).data)

    @extend_schema(summary="删除公告", responses={204: OpenApiResponse(description="已删除")})
    def delete(self, request, public_id: str):
        services.delete_announcement(public_id, operator=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
