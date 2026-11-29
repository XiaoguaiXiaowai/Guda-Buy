"""业务审计写入（架构文档 5.5 / 10.2 / T2.2）。

约定：
- `Actor` 由视图从 `request` 构造，服务层只接收该数据类，不接触 HTTP 对象。
- `record` 在业务事务内写入；写入失败直接抛异常，使业务变更一并回滚。
- `changes` 先按对象类型白名单过滤字段，再对敏感字段统一脱敏为 `"***"`。
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from apps.common.request_id import get_request_id
from apps.console.models import AuditLog

SENSITIVE_VALUE = "***"

# 命中关键词即视为敏感字段：只记录掩码，不落明文
SENSITIVE_KEYWORDS = (
    "password",
    "passwd",
    "secret",
    "token",
    "phone",
    "mobile",
    "address",
    "id_card",
    "idcard",
    "bank_card",
    "cvv",
)

# 每个对象类型允许进入审计的字段；未登记的字段一律丢弃
FIELD_WHITELISTS: dict[str, frozenset[str]] = {
    "category": frozenset({"name", "parent", "sort_weight", "status"}),
    "product": frozenset(
        {"name", "status", "category", "main_image", "sort_weight", "price_min", "price_max"}
    ),
    "sku": frozenset(
        {
            "sku_code",
            "spec_text",
            "status",
            "stock",
            "locked_stock",
            "stock_capacity",
            "sale_price",
            "market_price",
            "change",
            "reason",
            "stock_before",
            "stock_after",
        }
    ),
    "page": frozenset({"title", "slug", "status", "published_at"}),
    "coupon": frozenset(
        {
            "name",
            "coupon_type",
            "value",
            "min_amount",
            "total_quantity",
            "per_user_limit",
            "scope_type",
            "status",
            "valid_from",
            "valid_to",
        }
    ),
    "review": frozenset({"status", "reject_reason", "rating"}),
    "order": frozenset({"status", "tracking_no", "payable_amount", "shipped_at", "reason"}),
    "conversation": frozenset({"status", "agent", "order"}),
    "user": frozenset({"is_active", "roles", "email", "nickname", "username"}),
    "role": frozenset({"name", "permissions"}),
    "export": frozenset({"resource", "filters", "row_count", "mode", "status"}),
}

DEFAULT_ALLOWED_FIELDS = frozenset({"status", "name", "title", "reason"})


@dataclass(frozen=True)
class Actor:
    """操作者快照：视图构造，服务层与审计模块共同使用。"""

    user: Any = None
    ip: str | None = None
    user_agent: str = ""
    request_id: str = ""

    @classmethod
    def from_request(cls, request) -> Actor:
        user = getattr(request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            user = None

        forwarded = (request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",")[0].strip()
        ip = forwarded or request.META.get("REMOTE_ADDR") or None
        request_id = getattr(request, "request_id", "") or get_request_id() or ""
        return cls(
            user=user,
            ip=ip,
            user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:255],
            request_id=request_id,
        )

    @property
    def operator_name(self) -> str:
        if self.user is None:
            return "system"
        name = getattr(self.user, "nickname", "") or getattr(self.user, "username", "")
        return (name or "system")[:64]

    @property
    def roles(self) -> list[str]:
        if self.user is None:
            return []
        return sorted(self.user.groups.values_list("name", flat=True))


def _is_sensitive(key: str) -> bool:
    lowered = key.lower()
    return any(word in lowered for word in SENSITIVE_KEYWORDS)


def _json_safe(value: Any) -> Any:
    """把 Decimal / 日期时间转为可写入 JSONField 的基础类型。"""
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    return value


def _clean_payload(payload: dict | None, allowed: frozenset[str]) -> dict | None:
    if payload is None:
        return None
    # 深拷贝：调用方后续修改业务对象不会污染审计内容
    snapshot = copy.deepcopy(payload)
    cleaned: dict[str, Any] = {}
    for key, value in snapshot.items():
        if _is_sensitive(key):
            cleaned[key] = SENSITIVE_VALUE
        elif key in allowed:
            cleaned[key] = _json_safe(value)
    return cleaned


def sanitize_changes(target_type: str, before: dict | None, after: dict | None) -> dict[str, dict]:
    """按对象类型白名单过滤并脱敏变更前后快照。"""
    allowed = FIELD_WHITELISTS.get(target_type, DEFAULT_ALLOWED_FIELDS)
    changes: dict[str, dict] = {}
    before_clean = _clean_payload(before, allowed)
    after_clean = _clean_payload(after, allowed)
    if before_clean is not None:
        changes["before"] = before_clean
    if after_clean is not None:
        changes["after"] = after_clean
    return changes


def record(
    actor: Actor | None,
    action: str,
    *,
    target=None,
    target_type: str = "",
    target_public_id: str = "",
    before: dict | None = None,
    after: dict | None = None,
    summary: str = "",
    result: str = AuditLog.Result.SUCCESS,
) -> AuditLog:
    """写入一条审计记录；不捕获异常，由调用方事务保证“有变更必有记录”。"""
    if target is not None:
        target_type = target_type or target._meta.model_name
        target_public_id = target_public_id or getattr(target, "public_id", "")

    actor = actor or Actor()
    changes = sanitize_changes(target_type, before, after)
    return AuditLog.objects.create(
        operator=actor.user,
        operator_name=actor.operator_name,
        roles=actor.roles,
        action=action[:64],
        target_type=target_type[:32],
        target_public_id=str(target_public_id)[:64],
        summary=(summary or "")[:255],
        changes=changes,
        result=result,
        ip=actor.ip,
        user_agent=actor.user_agent,
        request_id=actor.request_id,
    )
