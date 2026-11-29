"""管理端审计留存任务：先归档后删除（架构文档 10.4 / T2.7）。"""

import json
import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.console.models import AuditLog

logger = logging.getLogger("guda.admin")

ARCHIVE_DIR = "private/audit"


def _serialize(row: AuditLog) -> dict:
    return {
        "public_id": row.public_id,
        "operator": row.operator.public_id if row.operator_id else None,
        "operator_name": row.operator_name,
        "roles": row.roles,
        "action": row.action,
        "target_type": row.target_type,
        "target_public_id": row.target_public_id,
        "summary": row.summary,
        "changes": row.changes,
        "result": row.result,
        "ip": row.ip,
        "user_agent": row.user_agent,
        "request_id": row.request_id,
        "created_at": row.created_at.isoformat(),
    }


@shared_task(name="console.tasks.archive_audit_logs")
def archive_audit_logs() -> int:
    """归档并删除超过留存期的审计记录；归档失败不删除，可重复执行。"""
    retention_days = settings.CONSOLE_AUDIT_RETENTION_DAYS
    cutoff = timezone.now() - timedelta(days=retention_days)
    rows = list(
        AuditLog.objects.select_related("operator").filter(created_at__lt=cutoff).order_by("id")
    )
    if not rows:
        return 0

    payload = "\n".join(json.dumps(_serialize(row), ensure_ascii=False) for row in rows)
    filename = (
        f"{ARCHIVE_DIR}/audit-{timezone.localtime():%Y%m%d%H%M%S}-"
        f"{rows[0].pk}-{rows[-1].pk}.jsonl"
    )
    try:
        default_storage.save(filename, ContentFile(payload.encode("utf-8")))
    except Exception:
        logger.exception(
            "审计归档失败，已中止删除 count=%s",
            len(rows),
            extra={"action": "console.audit.archive", "result": "error"},
        )
        raise

    ids = [row.pk for row in rows]
    deleted, _ = AuditLog.objects.filter(pk__in=ids).delete()
    logger.info(
        "审计归档完成 archived=%s deleted=%s file=%s retention_days=%s",
        len(rows),
        deleted,
        filename,
        retention_days,
        extra={"action": "console.audit.archive", "result": "ok"},
    )
    return deleted
