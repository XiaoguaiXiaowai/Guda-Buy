"""数据导出编排（架构文档 7.5 / T6.2）。

资源注册表统一描述"可导出什么、包含哪些列、如何脱敏"：
- 列定义与各管理端列表页保持一致，避免导出与页面看到的口径不同。
- 订单手机号一律脱敏输出，不区分操作者角色，保证导出文件可安全流转。
- 同步导出返回内存中的 CSV；异步导出落 `ExportJob` 并由 Celery 生成私有文件。
"""

from __future__ import annotations

import csv
import io
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.catalog import selectors as catalog_selectors
from apps.common.crypto import mask_phone
from apps.common.exceptions import BusinessError
from apps.console import audit
from apps.console.models import ExportJob
from apps.orders import selectors as order_selectors
from apps.payments import selectors as payment_selectors

ADMIN_ROLE = "admin"


@dataclass(frozen=True)
class ExportResource:
    """一个可导出资源的完整描述。"""

    key: str
    label: str
    permission: str
    filter_keys: frozenset[str]
    columns: tuple[str, ...]
    queryset: Callable[[dict], QuerySet]
    rows: Callable[[Iterable], Iterable[tuple]]


@dataclass(frozen=True)
class SyncExport:
    """同步导出的内存结果。"""

    content: bytes
    filename: str
    row_count: int


def _money(value) -> str:
    return f"{value:.2f}"


def _moment(value) -> str:
    if not value:
        return ""
    return timezone.localtime(value).strftime("%Y-%m-%d %H:%M:%S")


def _orders_queryset(filters: dict) -> QuerySet:
    return (
        order_selectors.order_queryset(params=filters)
        .select_related("user")
        .prefetch_related("items")
    )


def _order_row(order) -> tuple:
    snapshot = dict(order.address_snapshot or {})
    return (
        order.order_no,
        order.get_status_display(),
        order.user.nickname or order.user.username,
        order.user.email,
        snapshot.get("receiver_name", ""),
        mask_phone(snapshot.get("phone", "")),
        _money(order.payable_amount),
        sum(item.quantity for item in order.items.all()),
        _moment(order.created_at),
    )


def _products_queryset(filters: dict) -> QuerySet:
    return catalog_selectors.admin_product_queryset(filters)


def _product_row(product) -> tuple:
    return (
        product.name,
        product.category.name if product.category_id else "",
        product.get_status_display(),
        _money(product.price_min),
        _money(product.price_max),
        product.sku_count,
        product.stock_total,
        _moment(product.updated_at),
    )


def _payments_queryset(filters: dict) -> QuerySet:
    return payment_selectors.admin_payment_queryset(filters)


def _payment_row(payment) -> tuple:
    return (
        payment.payment_no,
        payment.order.order_no,
        payment.order.user.nickname or payment.order.user.username,
        payment.get_channel_display(),
        _money(payment.amount),
        payment.get_status_display(),
        _moment(payment.paid_at),
        _moment(payment.created_at),
    )


RESOURCES: dict[str, ExportResource] = {
    "orders": ExportResource(
        key="orders",
        label="订单",
        permission="orders.view_all_order",
        filter_keys=frozenset({"status", "order_no", "email", "created_from", "created_to"}),
        columns=(
            "订单号",
            "订单状态",
            "下单用户",
            "用户邮箱",
            "收货人",
            "手机号",
            "应付金额",
            "商品件数",
            "创建时间",
        ),
        queryset=_orders_queryset,
        rows=_order_row,
    ),
    "products": ExportResource(
        key="products",
        label="商品",
        permission="catalog.view_product",
        filter_keys=frozenset({"status", "category", "search", "stock"}),
        columns=("商品名称", "分类", "状态", "最低价", "最高价", "SKU 数", "总库存", "更新时间"),
        queryset=_products_queryset,
        rows=_product_row,
    ),
    "payments": ExportResource(
        key="payments",
        label="支付流水",
        permission="payments.view_payment",
        filter_keys=frozenset({"status", "channel", "order_no", "payment_no"}),
        columns=("支付单号", "订单号", "用户", "渠道", "金额", "状态", "支付时间", "创建时间"),
        queryset=_payments_queryset,
        rows=_payment_row,
    ),
}


def get_resource(key: str) -> ExportResource:
    resource = RESOURCES.get((key or "").strip())
    if resource is None:
        raise BusinessError("COMMON_VALIDATION_ERROR", "不支持的导出资源", http_status=400)
    return resource


def normalize_filters(resource: ExportResource, raw: Any) -> dict[str, str]:
    """只保留资源声明的过滤条件，并统一转为去空白的字符串。"""
    if raw in (None, ""):
        return {}
    if not isinstance(raw, dict):
        raise BusinessError("COMMON_VALIDATION_ERROR", "filters 必须为对象", http_status=400)

    normalized: dict[str, str] = {}
    for key, value in raw.items():
        if key not in resource.filter_keys or value is None:
            continue
        text = str(value).strip()[:200]
        if text:
            normalized[key] = text
    return normalized


def estimate_rows(resource: ExportResource, filters: dict) -> int:
    return resource.queryset(filters).count()


def build_csv(resource: ExportResource, queryset: QuerySet) -> tuple[bytes, int]:
    """生成带 UTF-8 BOM 与中文表头的 CSV，返回内容与行数。"""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(resource.columns)

    count = 0
    for obj in queryset.iterator(chunk_size=1000):
        writer.writerow(resource.rows(obj))
        count += 1

    # BOM 保证 Excel 直接打开不乱码
    content = ("\ufeff" + buffer.getvalue()).encode("utf-8")
    return content, count


def export_filename(resource: ExportResource, moment) -> str:
    return f"{resource.label}-{timezone.localtime(moment):%Y%m%d%H%M%S}.csv"


def export_file_path(public_id: str) -> str:
    return f"{settings.CONSOLE_PRIVATE_EXPORT_DIR}/{public_id}.csv"


def _operator_name(user) -> str:
    return ((getattr(user, "nickname", "") or user.username) or "system")[:64]


def _audit_create(
    actor, resource: ExportResource, filters: dict, row_count: int, mode: str, job=None
):
    audit.record(
        actor,
        "console.export.create",
        target=job,
        target_type="export",
        summary=f"发起导出：{resource.label}（{row_count} 行，{mode}）",
        after={
            "resource": resource.key,
            "filters": filters,
            "row_count": row_count,
            "mode": mode,
            "status": job.status if job is not None else "SYNC",
        },
    )


def create_export(*, user, actor, resource_key: str, filters: Any) -> SyncExport | ExportJob:
    """创建导出：小数据量直接返回 CSV，大数据量落任务并交给 Celery。"""
    resource = get_resource(resource_key)
    if not user.has_perm(resource.permission):
        raise BusinessError("CONSOLE_FORBIDDEN", "无权限导出该资源", http_status=403)

    normalized = normalize_filters(resource, filters)
    queryset = resource.queryset(normalized)
    row_count = queryset.count()
    max_rows = settings.CONSOLE_EXPORT_MAX_ROWS
    if row_count > max_rows:
        raise BusinessError(
            "CONSOLE_EXPORT_LIMIT_EXCEEDED",
            f"单次最多导出 {max_rows} 行，当前 {row_count} 行",
            http_status=422,
            detail={"row_count": row_count, "max_rows": max_rows},
        )

    if row_count <= settings.CONSOLE_EXPORT_SYNC_LIMIT:
        content, actual = build_csv(resource, queryset)
        _audit_create(actor, resource, normalized, actual, mode="sync")
        return SyncExport(
            content=content,
            filename=export_filename(resource, timezone.now()),
            row_count=actual,
        )

    now = timezone.now()
    with transaction.atomic():
        job = ExportJob.objects.create(
            operator=user,
            operator_name=_operator_name(user),
            resource=resource.key,
            filters=normalized,
            status=ExportJob.Status.PENDING,
            expires_at=now + timedelta(hours=settings.CONSOLE_EXPORT_TTL_HOURS),
        )
        _audit_create(actor, resource, normalized, row_count, mode="async", job=job)
    return job


def is_admin(user) -> bool:
    return bool(user.is_superuser or user.groups.filter(name=ADMIN_ROLE).exists())


def can_access_job(user, job: ExportJob) -> bool:
    """发起人本人或管理员可查看与下载，其他身份按不存在处理。"""
    return job.operator_id == user.pk or is_admin(user)


def serialize_job(job: ExportJob) -> dict:
    resource = RESOURCES.get(job.resource)
    downloadable = (
        job.status == ExportJob.Status.SUCCESS
        and job.expires_at > timezone.now()
        and bool(job.file_path)
    )
    return {
        "public_id": job.public_id,
        "resource": job.resource,
        "resource_label": resource.label if resource else job.resource,
        "status": job.status,
        "status_text": job.get_status_display(),
        "row_count": job.row_count,
        "error_message": job.error_message,
        "filters": job.filters,
        "expires_at": job.expires_at,
        "created_at": job.created_at,
        "finished_at": job.finished_at,
        "downloadable": downloadable,
    }


def expire_export(job: ExportJob) -> None:
    """删除私有文件并标记过期；重复调用安全。"""
    if job.file_path and default_storage.exists(job.file_path):
        default_storage.delete(job.file_path)
    if job.status != ExportJob.Status.EXPIRED:
        job.status = ExportJob.Status.EXPIRED
        job.save(update_fields=["status"])
