"""C6 数据导出中心验收用例（T6.7 / V6-1 ~ V6-7）。"""

import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import override_settings
from django.utils import timezone
from rest_framework.throttling import ScopedRateThrottle

from apps.catalog.models import Category, Product, Sku
from apps.console import services
from apps.console.models import AuditLog, ExportJob
from apps.console.tasks import cleanup_expired_exports
from apps.console.tests.conftest import make_role_user
from apps.orders.models import Order, OrderItem
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db

EXPORT_URL = "/api/v1/admin/exports/"
PHONE = "13800138000"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    """导出文件写入临时 MEDIA_ROOT，避免污染开发目录。"""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def category():
    return Category.objects.create(name="导出分类", sort_weight=1)


@pytest.fixture
def product(category):
    return Product.objects.create(
        category=category,
        name="导出测试商品",
        status=Product.Status.ON_SALE,
        price_min=Decimal("19.90"),
        price_max=Decimal("29.90"),
    )


@pytest.fixture
def sku(product):
    return Sku.objects.create(
        product=product,
        sku_code="EXPORT-001",
        spec_text="标准",
        sale_price=Decimal("19.90"),
        stock=10,
        stock_capacity=100,
    )


@pytest.fixture
def paid_order(customer, sku):
    order = Order.objects.create(
        order_no="GD" + uuid.uuid4().hex[:18].upper(),
        user=customer,
        status=Order.Status.PAID,
        items_amount=Decimal("19.90"),
        discount_amount=Decimal("0.00"),
        shipping_amount=Decimal("0.00"),
        payable_amount=Decimal("19.90"),
        address_snapshot={
            "receiver_name": "张三",
            "phone": PHONE,
            "detail": "文三路 100 号",
        },
        address_public_id="addr-export-1",
        pay_expires_at=timezone.now() + timedelta(minutes=30),
        idempotency_request_hash="",
    )
    OrderItem.objects.create(
        order=order,
        sku=sku,
        product_name=sku.product.name,
        sku_spec=sku.spec_text,
        main_image="",
        unit_price=Decimal("19.90"),
        quantity=2,
        item_amount=Decimal("39.80"),
    )
    return order


@pytest.fixture
def payment(paid_order):
    return Payment.objects.create(
        payment_no="PAY" + uuid.uuid4().hex[:18].upper(),
        order=paid_order,
        channel=Payment.Channel.ALIPAY_MOCK,
        amount=Decimal("19.90"),
        status=Payment.Status.SUCCESS,
        paid_at=timezone.now(),
    )


@pytest.fixture
def other_operator():
    return make_role_user(
        username="console_operator_2",
        role="operator",
        permission_codes=(
            "console.export_data",
            "orders.view_all_order",
            "catalog.view_product",
            "payments.view_payment",
        ),
    )


def _create_job(user, *, resource="orders", status=ExportJob.Status.SUCCESS, with_file=False):
    job = ExportJob.objects.create(
        operator=user,
        operator_name=user.nickname or user.username,
        resource=resource,
        filters={},
        status=status,
        row_count=1 if status == ExportJob.Status.SUCCESS else 0,
        expires_at=timezone.now() + timedelta(hours=24),
    )
    if with_file:
        name = services.export_file_path(job.public_id)
        job.file_path = default_storage.save(name, ContentFile("\ufeff订单号\r\nGD1\r\n".encode()))
        job.save(update_fields=["file_path"])
    return job


# ---------------------------------------------------------------------------
# V6-1 同步导出
# ---------------------------------------------------------------------------
def test_sync_export_returns_bom_csv_with_masked_phone(client, operator, paid_order):
    client.force_authenticate(operator)

    response = client.post(
        EXPORT_URL, {"resource": "orders", "filters": {"status": "PAID"}}, format="json"
    )

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    text = response.content.decode("utf-8-sig")
    lines = text.splitlines()
    assert lines[0].split(",") == list(services.RESOURCES["orders"].columns)
    assert paid_order.order_no in text
    assert "138****8000" in text
    assert PHONE not in text
    assert not ExportJob.objects.exists()
    assert AuditLog.objects.filter(action="console.export.create").exists()


def test_sync_export_supports_products_and_payments(client, operator, product, sku, payment):
    client.force_authenticate(operator)

    for resource, expected_header in (
        ("products", "商品名称"),
        ("payments", "支付单号"),
    ):
        response = client.post(EXPORT_URL, {"resource": resource}, format="json")
        assert response.status_code == 200, response.content
        header = response.content.decode("utf-8-sig").splitlines()[0]
        assert header.split(",")[0] == expected_header


# ---------------------------------------------------------------------------
# V6-2 异步导出
# ---------------------------------------------------------------------------
def test_async_export_creates_job_and_worker_finishes(client, operator, paid_order):
    client.force_authenticate(operator)
    with override_settings(CONSOLE_EXPORT_SYNC_LIMIT=0):
        response = client.post(EXPORT_URL, {"resource": "orders"}, format="json")

    assert response.status_code == 201
    assert response.json()["status"] == "PENDING"

    job = ExportJob.objects.get(public_id=response.json()["public_id"])
    detail = client.get(f"{EXPORT_URL}{job.public_id}/")
    assert detail.status_code == 200
    assert detail.json()["status"] == "SUCCESS"
    assert detail.json()["row_count"] == 1
    assert detail.json()["downloadable"] is True
    assert default_storage.exists(job.file_path)


# ---------------------------------------------------------------------------
# V6-3 下载鉴权
# ---------------------------------------------------------------------------
def test_download_only_owner_or_admin(client, operator, other_operator, admin_user):
    job = _create_job(operator, with_file=True)
    url = f"{EXPORT_URL}{job.public_id}/download/"

    client.force_authenticate(operator)
    owner = client.get(url)
    assert owner.status_code == 200
    assert "attachment" in owner["Content-Disposition"]

    client.force_authenticate(other_operator)
    assert client.get(url).status_code == 404
    assert client.get(f"{EXPORT_URL}{job.public_id}/").status_code == 404

    client.force_authenticate(admin_user)
    assert client.get(url).status_code == 200

    client.force_authenticate(None)
    assert client.get(url).status_code == 401


def test_export_list_only_returns_own_jobs(client, operator, other_operator):
    mine = _create_job(operator)
    theirs = _create_job(other_operator, resource="products")

    client.force_authenticate(operator)
    response = client.get(EXPORT_URL)

    assert response.status_code == 200
    ids = {item["public_id"] for item in response.json()["results"]}
    assert ids == {mine.public_id}
    assert theirs.public_id not in ids


def test_support_without_export_permission_is_forbidden(client, support):
    client.force_authenticate(support)
    response = client.post(EXPORT_URL, {"resource": "orders"}, format="json")
    assert response.status_code == 403


def test_resource_requires_matching_view_permission(client):
    exporter = make_role_user(
        username="console_exporter_only",
        role="operator",
        permission_codes=("console.export_data",),
    )
    client.force_authenticate(exporter)

    response = client.post(EXPORT_URL, {"resource": "orders"}, format="json")

    assert response.status_code == 403
    assert ExportJob.objects.count() == 0


def test_unknown_resource_is_rejected(client, operator):
    client.force_authenticate(operator)
    response = client.post(EXPORT_URL, {"resource": "users"}, format="json")
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# V6-4 行数上限
# ---------------------------------------------------------------------------
def test_export_over_max_rows_is_rejected_without_job(client, operator, paid_order):
    client.force_authenticate(operator)
    with override_settings(CONSOLE_EXPORT_MAX_ROWS=0):
        response = client.post(EXPORT_URL, {"resource": "orders"}, format="json")

    assert response.status_code == 422
    assert response.json()["code"] == "CONSOLE_EXPORT_LIMIT_EXCEEDED"
    assert not ExportJob.objects.exists()


# ---------------------------------------------------------------------------
# V6-5 过期失效
# ---------------------------------------------------------------------------
def test_expired_job_download_returns_410_and_removes_file(client, operator):
    job = _create_job(operator, with_file=True)
    job.expires_at = timezone.now() - timedelta(minutes=1)
    job.save(update_fields=["expires_at"])
    file_path = job.file_path

    client.force_authenticate(operator)
    response = client.get(f"{EXPORT_URL}{job.public_id}/download/")

    assert response.status_code == 410
    assert response.json()["code"] == "CONSOLE_EXPORT_EXPIRED"
    job.refresh_from_db()
    assert job.status == ExportJob.Status.EXPIRED
    assert not default_storage.exists(file_path)


def test_unfinished_job_download_returns_409(client, operator):
    job = _create_job(operator, status=ExportJob.Status.RUNNING)

    client.force_authenticate(operator)
    response = client.get(f"{EXPORT_URL}{job.public_id}/download/")

    assert response.status_code == 409
    assert response.json()["code"] == "CONSOLE_EXPORT_NOT_READY"


# ---------------------------------------------------------------------------
# V6-6 清理任务
# ---------------------------------------------------------------------------
def test_cleanup_marks_expired_and_removes_orphan_files(operator):
    alive = _create_job(operator, with_file=True)
    expired = _create_job(operator, with_file=True)
    expired.expires_at = timezone.now() - timedelta(hours=1)
    expired.save(update_fields=["expires_at"])
    orphan_name = "private/exports/orphan-file.csv"
    default_storage.save(orphan_name, ContentFile(b"orphan"))

    removed = cleanup_expired_exports()

    assert removed == 1
    expired.refresh_from_db()
    alive.refresh_from_db()
    assert expired.status == ExportJob.Status.EXPIRED
    assert not default_storage.exists(expired.file_path)
    assert alive.status == ExportJob.Status.SUCCESS
    assert default_storage.exists(alive.file_path)
    assert not default_storage.exists(orphan_name)


# ---------------------------------------------------------------------------
# V6-7 审计与限流
# ---------------------------------------------------------------------------
def test_export_create_writes_audit_with_filters(client, operator, paid_order):
    client.force_authenticate(operator)

    client.post(EXPORT_URL, {"resource": "orders", "filters": {"status": "PAID"}}, format="json")

    log = AuditLog.objects.get(action="console.export.create")
    assert log.target_type == "export"
    assert log.changes["after"]["resource"] == "orders"
    assert log.changes["after"]["filters"] == {"status": "PAID"}
    assert log.changes["after"]["mode"] == "sync"


def test_export_create_is_rate_limited(client, operator, paid_order):
    cache.clear()
    client.force_authenticate(operator)

    # 直接改写限流类的速率表：DRF 在导入时已捕获 api_settings 字典
    with mock.patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"admin_export": "2/hour"}):
        first = client.post(EXPORT_URL, {"resource": "orders"}, format="json")
        second = client.post(EXPORT_URL, {"resource": "orders"}, format="json")
        third = client.post(EXPORT_URL, {"resource": "orders"}, format="json")

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert third.json()["code"] == "COMMON_RATE_LIMITED"
    assert AuditLog.objects.filter(action="console.export.create").count() == 2
