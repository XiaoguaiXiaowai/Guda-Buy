"""C7 管理端加固用例：写接口限流（T7.1 / V7-2）与可观测性指标（T7.5 / V7-6）。"""

from datetime import timedelta
from unittest import mock

import pytest
from django.conf import settings
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.console import metrics
from apps.console.models import AuditLog, ExportJob
from apps.console.tests.conftest import grant
from apps.console.throttles import AdminWriteThrottle, is_admin_write_request

pytestmark = pytest.mark.django_db


@pytest.fixture
def category_writer():
    user = User.objects.create_user(
        username="throttle_operator",
        email="throttle_operator@example.com",
        password="Passw0rd123",
    )
    grant(user, "catalog.add_category", "catalog.view_category")
    return user


def _framework_with_write_throttle(rate: str = "120/min") -> dict:
    framework = dict(settings.REST_FRAMEWORK)
    framework["DEFAULT_THROTTLE_RATES"] = {
        **framework["DEFAULT_THROTTLE_RATES"],
        "admin_write": rate,
    }
    return framework


@pytest.mark.parametrize(
    ("method", "path", "expected"),
    [
        ("POST", "/api/v1/admin/products/", True),
        ("PATCH", "/api/v1/admin/orders/X/ship/", True),
        ("DELETE", "/api/v1/admin/users/x/", True),
        ("GET", "/api/v1/admin/products/", False),
        ("POST", "/api/v1/orders/", False),
        ("POST", "/api/v1/auth/login/", False),
    ],
)
def test_is_admin_write_request(method, path, expected):
    request = type("Request", (), {"method": method, "path": path})()
    assert is_admin_write_request(request) is expected


def test_admin_write_throttled_after_limit(client, category_writer):
    # 测试环境默认清空限流类，这里显式挂到 APIView 上验证 429 行为
    with (
        override_settings(REST_FRAMEWORK=_framework_with_write_throttle("2/min")),
        mock.patch.object(APIView, "throttle_classes", [AdminWriteThrottle]),
    ):
        cache.clear()
        client.force_authenticate(user=category_writer)

        for index in range(2):
            response = client.post(
                "/api/v1/admin/categories/", {"name": f"限流分类{index}"}, format="json"
            )
            assert response.status_code == 201

        response = client.post("/api/v1/admin/categories/", {"name": "超限分类"}, format="json")
        assert response.status_code == 429
        body = response.json()
        assert body["code"] == "COMMON_RATE_LIMITED"
        assert body["detail"]["retry_after"] > 0
        assert response["Retry-After"]

        # 只读请求不占用写接口配额
        assert client.get("/api/v1/admin/categories/").status_code == 200


def test_non_admin_write_not_limited_by_admin_write():
    with override_settings(REST_FRAMEWORK=_framework_with_write_throttle("1/min")):
        cache.clear()
        for _ in range(3):
            # 前台下单接口不属于管理端写接口，未被 admin_write 限流拦截
            response = APIClient().post("/api/v1/orders/", {}, format="json")
            assert response.status_code != 429


def _make_audit(action: str, created_at=None) -> AuditLog:
    log = AuditLog.objects.create(action=action, target_type="product")
    if created_at is not None:
        AuditLog.objects.filter(pk=log.pk).update(created_at=created_at)
    return log


def _make_export(status: str, finished_at=None) -> ExportJob:
    job = ExportJob.objects.create(
        resource="orders",
        status=status,
        expires_at=timezone.now() + timedelta(hours=1),
        finished_at=finished_at,
    )
    return job


def test_collect_metrics_counts_writes_and_export_failures():
    now = timezone.now()
    cache.clear()
    _make_audit("catalog.product.publish", created_at=now)
    _make_audit("catalog.product.unpublish", created_at=now - timedelta(days=2))
    _make_export(ExportJob.Status.FAILED, finished_at=now)
    _make_export(ExportJob.Status.SUCCESS, finished_at=now)
    _make_export(ExportJob.Status.FAILED, finished_at=now - timedelta(days=2))

    snapshot = metrics.collect_metrics(since=now - timedelta(hours=24))

    assert snapshot["write_operations"] == 1
    assert snapshot["export_failures"] == 1
    assert snapshot["denied_access"] == 0
    assert snapshot["window_start"]


def test_record_denied_access_increments_counter():
    cache.clear()
    metrics.record_denied_access()
    metrics.record_denied_access()
    assert metrics.collect_metrics()["denied_access"] == 2


def test_console_metrics_command_writes_prometheus_textfile(tmp_path):
    cache.clear()
    output = tmp_path / "guda-admin.prom"

    call_command("console_metrics", "--hours", "1", "--textfile", str(output))

    content = output.read_text(encoding="utf-8")
    assert "guda_admin_write_operations 0" in content
    assert "guda_admin_export_failures 0" in content
    assert "guda_admin_denied_requests 0" in content
