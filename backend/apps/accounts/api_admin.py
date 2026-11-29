"""用户与角色管理端 HTTP 适配层（C5 / 架构文档 7.3.7）。"""

from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import selectors, services
from apps.accounts.models import User
from apps.accounts.serializers_admin import (
    AdminRoleCatalogSerializer,
    AdminUserDetailSerializer,
    AdminUserListSerializer,
    RolePermissionUpdateSerializer,
    UserRolesSerializer,
    UserStatusSerializer,
)
from apps.common.exceptions import BusinessError
from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser

USER_LIST_PARAMS = [
    OpenApiParameter("search", str, description="昵称 / 邮箱 / 用户名模糊搜索"),
    OpenApiParameter("status", str, description="状态筛选：active / inactive"),
    OpenApiParameter("role", str, description="角色组筛选，如 operator"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


def _fetch_user(public_id: str) -> User:
    user = selectors.get_admin_user(public_id)
    if user is None:
        raise BusinessError("ACCOUNTS_USER_NOT_FOUND", "用户不存在", http_status=404)
    return user


class AdminUserListView(generics.GenericAPIView):
    """GET /api/v1/admin/users/：脱敏用户列表。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("accounts.view_user",)}
    serializer_class = AdminUserListSerializer
    queryset = User.objects.none()

    @extend_schema(
        summary="管理端用户列表",
        description="手机号与邮箱脱敏；支持昵称/邮箱/用户名搜索、状态与角色筛选。",
        parameters=USER_LIST_PARAMS,
        responses={
            200: AdminUserListSerializer(many=True),
            403: OpenApiResponse(description="缺少 accounts.view_user"),
        },
    )
    def get(self, request):
        params = request.query_params
        queryset = selectors.admin_user_queryset(
            search=(params.get("search") or "").strip(),
            status=(params.get("status") or "").strip(),
            role=(params.get("role") or "").strip(),
        )
        page = self.paginate_queryset(queryset)
        data = [selectors.admin_user_payload(user) for user in page]
        return self.get_paginated_response(data)


class AdminUserDetailView(APIView):
    """GET /api/v1/admin/users/{public_id}/：脱敏用户详情。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("accounts.view_user",)}

    @extend_schema(
        summary="管理端用户详情",
        responses={
            200: AdminUserDetailSerializer,
            403: OpenApiResponse(description="缺少 accounts.view_user"),
            404: OpenApiResponse(description="用户不存在"),
        },
    )
    def get(self, request, public_id: str):
        return Response(selectors.admin_user_detail(_fetch_user(public_id)))


class AdminUserStatusView(APIView):
    """PATCH /api/v1/admin/users/{public_id}/status/：启用 / 停用。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PATCH": ("accounts.change_user",)}

    @extend_schema(
        summary="启用或停用账号",
        description="禁止停用自己；停用后立即失效全部 refresh 令牌，并写入审计。",
        request=UserStatusSerializer,
        responses={200: AdminUserDetailSerializer},
    )
    def patch(self, request, public_id: str):
        serializer = UserStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.set_user_status(
            public_id,
            is_active=serializer.validated_data["is_active"],
            operator=request.user,
            actor=Actor.from_request(request),
        )
        return Response(selectors.admin_user_detail(_fetch_user(public_id)))


class AdminUserPasswordResetView(APIView):
    """POST /api/v1/admin/users/{public_id}/password-reset/：触发重置密码邮件。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("accounts.change_user",)}

    @extend_schema(
        summary="触发重置密码邮件",
        description="复用既有邮件流程，响应不返回临时密码；写入审计。",
        request=None,
        responses={
            200: OpenApiResponse(description='{"sent": true}'),
            403: OpenApiResponse(description="缺少 accounts.change_user"),
            404: OpenApiResponse(description="用户不存在"),
        },
    )
    def post(self, request, public_id: str):
        services.admin_send_password_reset(
            public_id,
            operator=request.user,
            actor=Actor.from_request(request),
        )
        return Response({"sent": True})


class AdminUserRolesView(APIView):
    """PUT /api/v1/admin/users/{public_id}/roles/：设置用户角色组。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PUT": ("accounts.change_user_role",)}

    @extend_schema(
        summary="设置用户角色",
        description="禁止自我降级与移除最后一个管理员；admin 角色仅超管可授予或移除。",
        request=UserRolesSerializer,
        responses={200: AdminUserDetailSerializer},
    )
    def put(self, request, public_id: str):
        serializer = UserRolesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.set_user_roles(
            public_id,
            serializer.validated_data["roles"],
            operator=request.user,
            actor=Actor.from_request(request),
        )
        return Response(selectors.admin_user_detail(_fetch_user(public_id)))


class AdminRoleListView(APIView):
    """GET /api/v1/admin/roles/：角色与权限点清单。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("accounts.change_user_role",)}

    @extend_schema(
        summary="角色与权限点清单",
        description="按角色返回成员数与权限点集合，并按业务域分组返回可分配权限点。",
        responses={
            200: AdminRoleCatalogSerializer,
            403: OpenApiResponse(description="缺少 accounts.change_user_role"),
        },
    )
    def get(self, request):
        return Response(selectors.role_catalog(request.user))


class AdminRolePermissionsView(APIView):
    """PUT /api/v1/admin/roles/{name}/permissions/：调整角色权限点。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PUT": ("accounts.change_user_role",)}

    @extend_schema(
        summary="调整角色权限",
        description="仅可编辑 admin / operator / support；admin 角色仅超管可调整；变更写入审计。",
        request=RolePermissionUpdateSerializer,
        responses={
            200: AdminRoleCatalogSerializer,
            400: OpenApiResponse(description="权限点不存在"),
            403: OpenApiResponse(description="缺少权限或非超管调整 admin"),
            404: OpenApiResponse(description="角色不存在或不可编辑"),
        },
    )
    def put(self, request, name: str):
        serializer = RolePermissionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.update_role_permissions(
            name,
            serializer.validated_data["permissions"],
            operator=request.user,
            actor=Actor.from_request(request),
        )
        return Response(selectors.role_catalog(request.user))
