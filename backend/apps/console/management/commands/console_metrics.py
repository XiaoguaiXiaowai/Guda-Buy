"""console_metrics：输出管理端指标，供 Prometheus textfile collector 采集（T7.5）。

用法：
    python manage.py console_metrics                      # 打印 JSON
    python manage.py console_metrics --hours 1            # 指定窗口
    python manage.py console_metrics --textfile /path.prom # 写 Prometheus 文本指标
"""

import json
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.console import metrics

PROM_TEXT = """# HELP guda_admin_write_operations 窗口内管理端写操作数
# TYPE guda_admin_write_operations gauge
guda_admin_write_operations {write_operations}
# HELP guda_admin_export_failures 窗口内导出失败数
# TYPE guda_admin_export_failures gauge
guda_admin_export_failures {export_failures}
# HELP guda_admin_denied_requests 管理端 401/403 累计次数（缓存计数）
# TYPE guda_admin_denied_requests gauge
guda_admin_denied_requests {denied_access}
"""


class Command(BaseCommand):
    help = "输出管理端写操作、导出失败与拒绝访问指标"

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24, help="统计窗口（小时），默认 24")
        parser.add_argument("--textfile", default="", help="Prometheus textfile 输出路径")

    def handle(self, *args, **options):  # noqa: ARG002
        since = timezone.now() - timedelta(hours=options["hours"])
        snapshot = metrics.collect_metrics(since=since)

        if options["textfile"]:
            with open(options["textfile"], "w", encoding="utf-8") as handle:
                handle.write(PROM_TEXT.format(**snapshot))
            self.stdout.write(self.style.SUCCESS(f"已写入 {options['textfile']}"))
            return

        self.stdout.write(json.dumps(snapshot, ensure_ascii=False, indent=2))
