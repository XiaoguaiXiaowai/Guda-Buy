"""控制台权限点锚点与业务审计表（架构文档 5.5 / 6.3）。

`console.*` 权限点必须挂在某个模型上才能通过 Django 迁移落库；
`ConsolePermission` 不落表（managed=False），仅用于承载权限点。
`AuditLog` 为只增不改的业务审计表，不继承 `BaseModel`，无软删除字段。
`ExportJob` 记录异步导出任务；文件写入私有目录，仅通过鉴权接口下载。
"""

import uuid

from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """管理端写操作审计：成功必有记录，变更前后值已脱敏。"""

    class Result(models.TextChoices):
        SUCCESS = "SUCCESS", "成功"
        FAILED = "FAILED", "失败"

    public_id = models.CharField("对外标识", max_length=32, unique=True, editable=False)
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="操作者",
    )
    operator_name = models.CharField("操作者名称快照", max_length=64, blank=True, default="")
    roles = models.JSONField("角色快照", default=list, blank=True)
    action = models.CharField("审计动作", max_length=64, db_index=True)
    target_type = models.CharField("对象类型", max_length=32, db_index=True, blank=True, default="")
    target_public_id = models.CharField(
        "对象对外标识", max_length=64, db_index=True, blank=True, default=""
    )
    summary = models.CharField("摘要", max_length=255, blank=True, default="")
    changes = models.JSONField("变更前后", default=dict, blank=True)
    result = models.CharField("结果", max_length=16, choices=Result.choices, default=Result.SUCCESS)
    ip = models.GenericIPAddressField("客户端 IP", null=True, blank=True)
    user_agent = models.CharField("User-Agent", max_length=255, blank=True, default="")
    request_id = models.CharField("请求标识", max_length=64, db_index=True, blank=True, default="")
    created_at = models.DateTimeField("写入时间", auto_now_add=True, db_index=True)

    class Meta:
        db_table = "console_audit_logs"
        verbose_name = "管理端审计日志"
        verbose_name_plural = "管理端审计日志"
        ordering = ["-created_at", "-id"]
        # 审计权限点统一由 ConsolePermission 承载，避免模型默认权限重复落库
        default_permissions = ()
        indexes = [
            models.Index(
                fields=["target_type", "target_public_id", "created_at"],
                name="console_audit_target_idx",
            ),
            models.Index(fields=["operator", "created_at"], name="console_audit_operator_idx"),
            models.Index(fields=["action", "created_at"], name="console_audit_action_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.action}@{self.created_at:%Y-%m-%d %H:%M:%S}"

    def save(self, *args, **kwargs):
        if not self.public_id:
            self.public_id = uuid.uuid4().hex
        return super().save(*args, **kwargs)


class ExportJob(models.Model):
    """数据导出任务：小数据量同步返回，大数据量异步生成私有文件。"""

    class Status(models.TextChoices):
        PENDING = "PENDING", "排队中"
        RUNNING = "RUNNING", "生成中"
        SUCCESS = "SUCCESS", "已完成"
        FAILED = "FAILED", "已失败"
        EXPIRED = "EXPIRED", "已过期"

    public_id = models.CharField("对外标识", max_length=32, unique=True, editable=False)
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="发起人",
    )
    operator_name = models.CharField("发起人名称快照", max_length=64, blank=True, default="")
    resource = models.CharField("导出资源", max_length=32)
    filters = models.JSONField("查询条件快照", default=dict, blank=True)
    status = models.CharField("状态", max_length=16, choices=Status.choices, default=Status.PENDING)
    row_count = models.IntegerField("导出行数", default=0)
    file_path = models.CharField("私有文件路径", max_length=255, blank=True, default="")
    error_message = models.CharField("失败原因", max_length=255, blank=True, default="")
    expires_at = models.DateTimeField("过期时间")
    created_at = models.DateTimeField("创建时间", auto_now_add=True, db_index=True)
    finished_at = models.DateTimeField("完成时间", null=True, blank=True)

    class Meta:
        db_table = "console_export_jobs"
        verbose_name = "管理端导出任务"
        verbose_name_plural = "管理端导出任务"
        ordering = ["-created_at", "-id"]
        default_permissions = ()
        indexes = [
            models.Index(fields=["operator", "created_at"], name="console_export_operator_idx"),
            models.Index(fields=["status", "expires_at"], name="console_export_expiry_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.resource}@{self.created_at:%Y-%m-%d %H:%M:%S}"

    def save(self, *args, **kwargs):
        if not self.public_id:
            self.public_id = uuid.uuid4().hex
        return super().save(*args, **kwargs)


class ConsolePermission(models.Model):
    class Meta:
        managed = False
        db_table = "console_permissions"
        verbose_name = "控制台权限点"
        verbose_name_plural = "控制台权限点"
        permissions = [
            ("view_dashboard", "可查看管理仪表盘"),
            ("view_auditlog", "可查看审计日志"),
            ("export_data", "可发起数据导出"),
        ]

    def __str__(self) -> str:
        return "控制台权限点"
