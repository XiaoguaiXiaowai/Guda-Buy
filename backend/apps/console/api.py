"""管理控制台 HTTP 适配层：权限快照、仪表盘、审计与数据导出（T0.4 / T2.4 / T3.2 / T6）。"""

from datetime import datetime, time, timedelta
from urllib.parse import quote

from django.contrib.auth.models import Permission
from django.core.files.storage import default_storage
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.console import selectors, services
from apps.console.audit import Actor
from apps.console.menu import build_menu
from apps.console.models import AuditLog, ExportJob
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.console.selectors import get_dashboard_summary
from apps.console.serializers import (
    AdminSnapshotSerializer,
    AuditLogDetailSerializer,
    AuditLogListSerializer,
    DashboardSummarySerializer,
    ExportCreateSerializer,
    ExportJobSerializer,
)
from apps.console.tasks import generate_export_job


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


def _get_export_job(user, public_id: str) -> ExportJob:
    """发起人或管理员可见；其他身份统一 404，避免枚举任务。"""
    job = ExportJob.objects.filter(public_id=public_id).first()
    if job is None or not services.can_access_job(user, job):
        raise BusinessError("COMMON_NOT_FOUND", "导出任务不存在", http_status=404)
    return job


class AdminExportListCreateView(generics.GenericAPIView):
    """GET 我的导出任务；POST 创建导出（同步 CSV 或异步任务）。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("console.export_data",), "POST": ("console.export_data",)}
    serializer_class = ExportJobSerializer
    queryset = ExportJob.objects.none()
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "admin_export"

    @extend_schema(
        summary="我的导出任务",
        description="仅返回当前操作者发起的任务，按创建时间倒序分页。",
        parameters=[
            OpenApiParameter("page", int, description="页码，从 1 开始"),
            OpenApiParameter("page_size", int, description="每页条数，最大 100"),
        ],
        responses={200: ExportJobSerializer(many=True)},
    )
    def get(self, request):
        queryset = ExportJob.objects.filter(operator=request.user)
        page = self.paginate_queryset(queryset)
        data = [services.serialize_job(job) for job in page]
        return self.get_paginated_response(data)

    @extend_schema(
        summary="创建数据导出",
        description=(
            "按当前列表筛选条件导出订单、商品或支付流水；"
            "不超过同步阈值直接返回 CSV，超过则创建异步任务返回 201。"
        ),
        request=ExportCreateSerializer,
        responses={
            200: OpenApiResponse(description="同步导出，响应体为带 BOM 的 CSV 文件"),
            201: ExportJobSerializer,
            422: OpenApiResponse(description="超过单次导出行数上限"),
        },
    )
    def post(self, request):
        serializer = ExportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.create_export(
            user=request.user,
            actor=Actor.from_request(request),
            resource_key=serializer.validated_data["resource"],
            filters=serializer.validated_data.get("filters") or {},
        )

        if isinstance(result, services.SyncExport):
            response = HttpResponse(result.content, content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = (
                f"attachment; filename*=UTF-8''{quote(result.filename)}"
            )
            response["X-Export-Rows"] = str(result.row_count)
            return response

        # 先取创建时快照再投递任务，返回值稳定为 PENDING
        payload = services.serialize_job(result)
        generate_export_job.delay(result.public_id)
        return Response(payload, status=201)


class AdminExportDetailView(APIView):
    """GET 导出任务状态：本人或管理员。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("console.export_data",)}

    @extend_schema(
        summary="导出任务状态",
        responses={
            200: ExportJobSerializer,
            404: OpenApiResponse(description="任务不存在或无权查看"),
        },
    )
    def get(self, request, public_id: str):
        job = _get_export_job(request.user, public_id)
        return Response(services.serialize_job(job))


class AdminExportDownloadView(APIView):
    """GET 下载导出文件：FileResponse 不暴露私有目录真实路径。"""

    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("console.export_data",)}
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "admin_export"

    @extend_schema(
        summary="下载导出文件",
        responses={
            200: OpenApiResponse(description="CSV 文件流"),
            404: OpenApiResponse(description="任务不存在或无权下载"),
            409: OpenApiResponse(description="任务未完成或已失败"),
            410: OpenApiResponse(description="文件已过期"),
        },
    )
    def get(self, request, public_id: str):
        job = _get_export_job(request.user, public_id)
        now = timezone.now()

        if job.status == ExportJob.Status.EXPIRED or job.expires_at <= now:
            services.expire_export(job)
            raise BusinessError("CONSOLE_EXPORT_EXPIRED", "导出文件已过期", http_status=410)
        if job.status == ExportJob.Status.FAILED:
            raise BusinessError(
                "CONSOLE_EXPORT_NOT_READY",
                job.error_message or "导出任务失败，请重新发起",
                http_status=409,
            )
        if job.status in (ExportJob.Status.PENDING, ExportJob.Status.RUNNING):
            raise BusinessError("CONSOLE_EXPORT_NOT_READY", "导出文件尚未生成", http_status=409)
        if not job.file_path or not default_storage.exists(job.file_path):
            services.expire_export(job)
            raise BusinessError("CONSOLE_EXPORT_EXPIRED", "导出文件已过期", http_status=410)

        resource = services.get_resource(job.resource)
        filename = services.export_filename(resource, job.created_at)
        return FileResponse(
            default_storage.open(job.file_path, "rb"),
            as_attachment=True,
            filename=filename,
            content_type="text/csv",
        )
