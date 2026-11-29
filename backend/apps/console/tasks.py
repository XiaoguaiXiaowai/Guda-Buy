"""管理端异步任务：审计归档、导出生成与过期清理（架构文档 10.4 / T2.7 / T6.4 / T6.7）。"""

import json
import logging
import time
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.console.models import AuditLog, ExportJob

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


@shared_task(name="console.tasks.generate_export_job")
def generate_export_job(public_id: str) -> str:
    """生成异步导出文件：PENDING → RUNNING → SUCCESS / FAILED。"""
    # 延迟导入，避免 Celery 自动发现时与业务 selectors 形成循环依赖
    from apps.console import services

    job = ExportJob.objects.filter(public_id=public_id).first()
    if job is None or job.status != ExportJob.Status.PENDING:
        return "skipped"

    job.status = ExportJob.Status.RUNNING
    job.save(update_fields=["status"])
    started = time.monotonic()
    saved_path = ""
    try:
        resource = services.get_resource(job.resource)
        queryset = resource.queryset(job.filters)
        row_count = queryset.count()
        if row_count > settings.CONSOLE_EXPORT_MAX_ROWS:
            raise ValueError(f"导出行数超过上限 {settings.CONSOLE_EXPORT_MAX_ROWS}")

        content, row_count = services.build_csv(resource, queryset)
        saved_path = default_storage.save(
            services.export_file_path(job.public_id), ContentFile(content)
        )
        job.status = ExportJob.Status.SUCCESS
        job.file_path = saved_path
        job.row_count = row_count
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "file_path", "row_count", "finished_at"])
    except Exception as exc:  # noqa: BLE001 - 任务失败需落状态与原因，不向上抛出
        if saved_path and default_storage.exists(saved_path):
            default_storage.delete(saved_path)
        job.status = ExportJob.Status.FAILED
        job.file_path = ""
        job.error_message = str(exc)[:255] or "导出生成失败"
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "file_path", "error_message", "finished_at"])
        logger.exception(
            "导出任务失败 public_id=%s resource=%s",
            job.public_id,
            job.resource,
            extra={"action": "console.export.generate", "result": "error"},
        )
        return "failed"

    logger.info(
        "导出任务完成 public_id=%s resource=%s rows=%s elapsed=%.3fs",
        job.public_id,
        job.resource,
        job.row_count,
        time.monotonic() - started,
        extra={"action": "console.export.generate", "result": "ok"},
    )
    return "success"


def _remove_orphan_files() -> int:
    """清理私有导出目录中不对应任何任务的孤儿文件。"""
    directory = settings.CONSOLE_PRIVATE_EXPORT_DIR
    _dirs, files = default_storage.listdir(directory)
    known = {
        f"{public_id}.csv" for public_id in ExportJob.objects.values_list("public_id", flat=True)
    }
    removed = 0
    for name in files:
        if name in known:
            continue
        default_storage.delete(f"{directory}/{name}")
        removed += 1
    return removed


@shared_task(name="console.tasks.cleanup_expired_exports")
def cleanup_expired_exports() -> int:
    """删除过期导出文件并标记 EXPIRED，随后清理孤儿文件。"""
    from apps.console import services

    expired = list(
        ExportJob.objects.filter(expires_at__lte=timezone.now()).exclude(
            status=ExportJob.Status.EXPIRED
        )
    )
    for job in expired:
        services.expire_export(job)

    orphans = _remove_orphan_files()
    logger.info(
        "导出清理完成 expired=%s orphans=%s",
        len(expired),
        orphans,
        extra={"action": "console.export.cleanup", "result": "ok"},
    )
    return len(expired)
