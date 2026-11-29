"""管理控制台只读聚合（架构文档 7.3.1 / T3.1、T3.2）。

仪表盘只做跨域只读聚合，不承载业务规则：
- 今日订单数：今天创建的全部未删除订单（含已取消）。
- 今日 GMV：今天支付且仍处于已支付/已发货/已完成状态的订单应付金额之和。
- 待发货：全部未删除的已支付订单。
- 待审核评价：状态为 PENDING 的未删除评价。
- 未处理会话：待接入或进行中的未删除会话。
- 低库存：在售商品下可售库存不高于 `CATALOG_LOW_STOCK_THRESHOLD` 的在售 SKU。
- 新增用户：今天创建的未删除、非后台账号。
"""

import hashlib
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Product, Sku
from apps.console.models import AuditLog
from apps.orders.models import Order
from apps.reviews.models import Review
from apps.support.models import SupportConversation

GMV_ORDER_STATUSES = (
    Order.Status.PAID,
    Order.Status.SHIPPED,
    Order.Status.COMPLETED,
)
OPEN_CONVERSATION_STATUSES = (
    SupportConversation.Status.WAITING,
    SupportConversation.Status.ACTIVE,
)

# 待办定义：只有存在对应页面、且操作者拥有页面权限时才下发
DASHBOARD_TODO_DEFINITIONS = (
    {
        "key": "pending_shipment",
        "title": "待发货订单",
        "metric": "pending_shipment",
        "path": "/admin/orders?status=PAID",
        "permission": "orders.view_all_order",
    },
    {
        "key": "pending_reviews",
        "title": "待审核评价",
        "metric": "pending_reviews",
        "path": "/admin/reviews?status=PENDING",
        "permission": "reviews.view_review",
    },
    {
        "key": "open_conversations",
        "title": "未处理会话",
        "metric": "open_conversations",
        "path": "/admin/support?status=OPEN",
        "permission": "support.view_conversation",
    },
    {
        "key": "low_stock",
        "title": "低库存 SKU",
        "metric": "low_stock",
        "path": "/admin/products?stock=low",
        "permission": "catalog.view_product",
    },
)


def _today_range():
    now = timezone.localtime()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


def _money(value) -> str:
    return f"{Decimal(value or 0):.2f}"


def dashboard_metrics() -> dict:
    """一次聚合出 7 项指标；全部只统计未删除数据，避免逐行查询。"""
    start, end = _today_range()
    orders = Order.objects.filter(is_deleted=False)

    today_orders = orders.filter(created_at__gte=start, created_at__lt=end).count()
    today_gmv = orders.filter(
        paid_at__gte=start,
        paid_at__lt=end,
        status__in=GMV_ORDER_STATUSES,
    ).aggregate(total=Sum("payable_amount"))["total"] or Decimal("0.00")
    pending_shipment = orders.filter(status=Order.Status.PAID).count()
    pending_reviews = Review.objects.filter(is_deleted=False, status=Review.Status.PENDING).count()
    open_conversations = SupportConversation.objects.filter(
        is_deleted=False, status__in=OPEN_CONVERSATION_STATUSES
    ).count()
    low_stock = Sku.objects.filter(
        is_deleted=False,
        status=Sku.Status.ON_SALE,
        stock__lte=settings.CATALOG_LOW_STOCK_THRESHOLD,
        product__is_deleted=False,
        product__status=Product.Status.ON_SALE,
    ).count()
    new_users = User.objects.filter(
        is_deleted=False,
        is_staff=False,
        created_at__gte=start,
        created_at__lt=end,
    ).count()

    return {
        "today_orders": today_orders,
        "today_gmv": _money(today_gmv),
        "pending_shipment": pending_shipment,
        "pending_reviews": pending_reviews,
        "open_conversations": open_conversations,
        "low_stock": low_stock,
        "new_users": new_users,
    }


def dashboard_todos(metrics: dict, user) -> list[dict]:
    """按指标数量与操作者权限生成待办，零待办不下发。"""
    todos: list[dict] = []
    for definition in DASHBOARD_TODO_DEFINITIONS:
        count = metrics.get(definition["metric"], 0)
        if not count or not user.has_perm(definition["permission"]):
            continue
        todos.append(
            {
                "key": definition["key"],
                "title": definition["title"],
                "count": count,
                "path": definition["path"],
            }
        )
    return todos


def dashboard_cache_key(user) -> str:
    """缓存按角色维度隔离；单独授权账号再叠加权限指纹，避免串用。"""
    if user.is_superuser:
        role_part = "superuser"
        permission_part = "all"
    else:
        roles = sorted(user.groups.values_list("name", flat=True))
        role_part = "|".join(roles) or "custom"
        digest = hashlib.sha256(
            "|".join(sorted(user.get_all_permissions())).encode("utf-8")
        ).hexdigest()
        permission_part = digest[:16]
    return f"console:dashboard:summary:{role_part}:{permission_part}"


def audit_log_queryset(
    *,
    start=None,
    end=None,
    operator_public_id: str = "",
    action: str = "",
    target_type: str = "",
    target_public_id: str = "",
):
    """审计列表：强制带时间范围，其余条件均可选。"""
    queryset = AuditLog.objects.select_related("operator")
    if start is not None:
        queryset = queryset.filter(created_at__gte=start)
    if end is not None:
        queryset = queryset.filter(created_at__lte=end)
    if operator_public_id:
        queryset = queryset.filter(operator__public_id=operator_public_id)
    if action:
        queryset = queryset.filter(action=action)
    if target_type:
        queryset = queryset.filter(target_type=target_type)
    if target_public_id:
        queryset = queryset.filter(target_public_id=target_public_id)
    return queryset


def get_audit_log(public_id: str) -> AuditLog | None:
    return AuditLog.objects.select_related("operator").filter(public_id=public_id).first()


def get_dashboard_summary(user) -> dict:
    """返回带生成时间的仪表盘快照；60 秒内同一角色复用缓存。"""
    key = dashboard_cache_key(user)
    cached = cache.get(key)
    if cached is not None:
        return cached

    metrics = dashboard_metrics()
    payload = {
        "generated_at": timezone.now().isoformat(),
        "metrics": metrics,
        "todos": dashboard_todos(metrics, user),
    }
    cache.set(key, payload, timeout=settings.CONSOLE_DASHBOARD_CACHE_SECONDS)
    return payload
