"""控制台权限点锚点（架构文档 6.3）。

`console.*` 权限点必须挂在某个模型上才能通过 Django 迁移落库；
该模型不落表（managed=False），仅用于承载权限点，避免引入无业务含义的数据表。
"""

from django.db import models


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
