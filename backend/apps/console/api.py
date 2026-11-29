"""管理控制台 HTTP 适配层：权限快照、仪表盘与审计（T0.4 / T3.2 / T2.4）。"""

from datetime import datetime, time, timedelta

from django.contrib.auth.models import Permission
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.console import selectors
from apps.console.menu import build_menu
from apps.console.models import AuditLog
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.console.selectors import get_dashboard_summary
from apps.console.serializers import (
    AdminSnapshotSerializer,
    AuditLogDetailSerializer,
    AuditLogListSerializer,
    DashboardSummarySerializer,
)


def _all_permission_codes() -> list[str]:
    rows = Permission.objects.values_list("content_type__app_label", "codename")
    return sorted(f"{app_label}.{codename}" for app_label, codename in rows)


def _permission_codes(user) -> list[str]:
    if user.is_superuser:
        return _all_permission_codes()
    return sorted(user.get_all_permissions())


class ConsoleMeView(APIView):
    """GET /api/v1/admin/me/：管理端唯一能力发现入口。"""

    permission_classes = [IsConsoleUser]

    @extend_schema(
        summary="管理端权限快照",
        description="返回当前操作者资料、权限点集合与按权限过滤后的菜单树。",
        responses={
            200: AdminSnapshotSerializer,
            401: OpenApiResponse(description="未登录或令牌失效"),
            403: OpenApiResponse(description="非管理端身份或无任何菜单权限"),
        },
    )
    def get(self, request):
        user = request.user
        menus = build_menu(user)
        if not menus:
            raise BusinessError("CONSOLE_MENU_EMPTY", "账号没有任何管理端菜单权限", http_status=403)

        return Response(
            {
                "user": {
                    "public_id": user.public_id,
                    "nickname": user.nickname,
                    "email": user.email,
                    "roles": sorted(user.groups.values_list("name", flat=True)),
                },
                "permissions": _permission_codes(user),
                "menus": menus,
            }
        )


class ConsoleDashboardSummaryView(APIView):
    """GET /api/v1/admin/dashboard/summary/：今日经营指标与待办。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = "console.view_dashboard"

    @extend_schema(
        summary="管理端仪表盘摘要",
        description=(
            "聚合今日订单、GMV、待发货、待审核评价、未处理会话、低库存与新增用户；"
            "结果按角色维度缓存 60 秒，并附带生成时间。"
        ),
        responses={
            200: DashboardSummarySerializer,
            401: OpenApiResponse(description="未登录或令牌失效"),
            403: OpenApiResponse(description="非管理端身份或缺少 console.view_dashboard"),
        },
    )
    def get(self, request):
        return Response(get_dashboard_summary(request.user))


def _parse_time_bound(raw: str, *, end_of_day: bool):
    """支持 ISO 日期或日期时间；纯日期按当天起止解释。"""
    value = (raw or "").strip()
    if not value:
        return None

    # 纯日期（无时间部分）按当天起止解释，避免与“当天 00:00”混淆
    if "T" not in value and " " not in value:
        date_value = parse_date(value)
        if date_value is None:
            raise BusinessError(
                "COMMON_VALIDATION_ERROR", "时间格式需为 ISO 日期或日期时间", http_status=400
            )
        moment = datetime.combine(date_value, time.max if end_of_day else time.min)
        return timezone.make_aware(moment)

    parsed = parse_datetime(value)
    if parsed is None:
        raise BusinessError(
            "COMMON_VALIDATION_ERROR", "时间格式需为 ISO 日期或日期时间", http_status=400
        )
    return parsed if timezone.is_aware(parsed) else timezone.make_aware(parsed)


def _audit_time_range(query_params) -> tuple:
    """审计查询必须带时间范围；缺一端时按另一端推算近 7 天。"""
    raw_start = query_params.get("start", "")
    raw_end = query_params.get("end", "")
    if not (raw_start or "").strip() and not (raw_end or "").strip():
        raise BusinessError(
            "COMMON_VALIDATION_ERROR",
            "审计查询必须指定时间范围（start / end）",
            http_status=400,
        )

    end = _parse_time_bound(raw_end, end_of_day=True) or timezone.now()
    start = _parse_time_bound(raw_start, end_of_day=False) or (end - timedelta(days=7))
    if start > end:
        raise BusinessError("COMMON_VALIDATION_ERROR", "开始时间必须早于结束时间", http_status=400)
    return start, end


class AdminAuditLogListView(generics.GenericAPIView):
    """GET /api/v1/admin/audit-logs/：按时间范围与条件查询审计。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("console.view_auditlog",)}
    serializer_class = AuditLogListSerializer
    queryset = AuditLog.objects.none()

    @extend_schema(
        summary="审计日志列表",
        description="必须带时间范围；支持操作者、动作、对象类型与对象标识过滤。",
        parameters=[
            OpenApiParameter("start", str, description="开始时间（ISO 日期或日期时间）"),
            OpenApiParameter("end", str, description="结束时间（ISO 日期或日期时间）"),
            OpenApiParameter("operator", str, description="操作者 public_id"),
            OpenApiParameter("action", str, description="审计动作，如 catalog.product.publish"),
            OpenApiParameter("target_type", str, description="对象类型，如 product"),
            OpenApiParameter("target_public_id", str, description="对象对外标识"),
            OpenApiParameter("page", int, description="页码，从 1 开始"),
            OpenApiParameter("page_size", int, description="每页条数，最大 100"),
        ],
        responses={
            200: AuditLogListSerializer(many=True),
            400: OpenApiResponse(description="缺少时间范围或格式非法"),
            403: OpenApiResponse(description="缺少 console.view_auditlog"),
        },
    )
    def get(self, request):
        params = request.query_params
        start, end = _audit_time_range(params)
        queryset = selectors.audit_log_queryset(
            start=start,
            end=end,
            operator_public_id=(params.get("operator") or "").strip(),
            action=(params.get("action") or "").strip(),
            target_type=(params.get("target_type") or "").strip(),
            target_public_id=(params.get("target_public_id") or "").strip(),
        )
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)


class AdminAuditLogDetailView(APIView):
    """GET /api/v1/admin/audit-logs/{public_id}/：审计详情与变更前后。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("console.view_auditlog",)}

    @extend_schema(
        summary="审计日志详情",
        responses={
            200: AuditLogDetailSerializer,
            403: OpenApiResponse(description="缺少 console.view_auditlog"),
            404: OpenApiResponse(description="审计记录不存在"),
        },
    )
    def get(self, request, public_id: str):  # noqa: ARG002
        log = selectors.get_audit_log(public_id)
        if log is None:
            raise BusinessError("COMMON_NOT_FOUND", "审计记录不存在", http_status=404)
        return Response(AuditLogDetailSerializer(log).data)
