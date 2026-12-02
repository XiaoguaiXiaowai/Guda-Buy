"""管理端可观测性指标（架构文档 10.3 / T7.5）。

- 写操作量：`AuditLog` 在窗口内的记录数；
- 导出失败数：窗口内状态为 `FAILED` 的 `ExportJob`；
- 403 次数：`log_console_denied` 命中的计数，存于缓存（Redis），不落数据库。

指标采集失败不得影响业务主流程，所有写入均静默降级。
"""

import logging
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from apps.console.models import AuditLog, ExportJob

logger = logging.getLogger("guda.admin")

DENIED_CACHE_KEY = "console:denied:total"


def record_denied_access() -> None:
    """累加管理端 401/403 次数；缓存不可用时只记录日志。"""
    try:
        cache.add(DENIED_CACHE_KEY, 0, timeout=None)
        cache.incr(DENIED_CACHE_KEY)
    except ValueError:
        # 键在 add 与 incr 之间被淘汰或类型异常时重置
        cache.set(DENIED_CACHE_KEY, 1, timeout=None)
    except Exception:  # noqa: BLE001 - 指标失败不阻断拒绝访问流程
        logger.warning(
            "管理端拒绝访问计数写入失败",
            extra={"action": "console.metrics.denied", "result": "error"},
        )


def collect_metrics(since=None) -> dict:
    """汇总窗口内管理端指标，默认近 24 小时。"""
    window_start = since or (timezone.now() - timedelta(hours=24))
    return {
        "window_start": window_start.isoformat(),
        "generated_at": timezone.now().isoformat(),
        "write_operations": AuditLog.objects.filter(created_at__gte=window_start).count(),
        "export_failures": ExportJob.objects.filter(
            status=ExportJob.Status.FAILED,
            finished_at__gte=window_start,
        ).count(),
        "denied_access": int(cache.get(DENIED_CACHE_KEY, 0) or 0),
    }
