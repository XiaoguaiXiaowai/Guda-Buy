"""C2 审计与操作追溯验收用例（T2.8 / V2-1 ~ V2-7）。"""

import uuid
from datetime import timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.db import IntegrityError
from django.utils import timezone

from apps.catalog import services as catalog_services
from apps.catalog.models import Category, Product, Sku, StockLog
from apps.cms import services as cms_services
from apps.cms.models import CmsPage, CmsSection
from apps.console import audit
from apps.console.audit import Actor, sanitize_changes
from apps.console.models import AuditLog
from apps.console.tasks import archive_audit_logs
from apps.console.tests.conftest import grant
from apps.coupons import services as coupon_services
from apps.orders import services as order_services
from apps.orders.models import Order, OrderItem
from apps.reviews import services as review_services
from apps.reviews.models import Review
from apps.support import services as support_services

pytestmark = pytest.mark.django_db

AUDIT_URL = "/api/v1/admin/audit-logs/"


# ---------------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def actor(operator):
    return Actor(
        user=operator,
        ip="10.1.2.3",
        user_agent="pytest-agent",
        request_id="req-unit-1",
    )


@pytest.fixture
def category():
    return Category.objects.create(name="审计分类", sort_weight=1)


@pytest.fixture
def product(category):
    return Product.objects.create(
        category=category,
        name="审计测试商品",
        status=Product.Status.DRAFT,
        price_min=Decimal("10.00"),
        price_max=Decimal("10.00"),
    )


@pytest.fixture
def sku(product):
    return Sku.objects.create(
        product=product,
        sku_code="AUDIT-001",
        spec_text="标准",
        sale_price=Decimal("10.00"),
        stock=10,
        stock_capacity=100,
    )


@pytest.fixture
def paid_order(customer, sku):
    order = Order.objects.create(
        order_no="GD" + uuid.uuid4().hex[:18].upper(),
        user=customer,
        status=Order.Status.PAID,
        items_amount=Decimal("10.00"),
        discount_amount=Decimal("0.00"),
        shipping_amount=Decimal("0.00"),
        payable_amount=Decimal("10.00"),
        address_snapshot={
            "receiver_name": "张三",
            "phone": "13800138000",
            "detail": "文三路 100 号",
        },
        address_public_id="addr-audit-1",
        pay_expires_at=timezone.now() + timedelta(minutes=30),
        idempotency_request_hash="",
    )
    OrderItem.objects.create(
        order=order,
        sku=sku,
        product_name=sku.product.name,
        sku_spec=sku.spec_text,
        main_image="",
        unit_price=Decimal("10.00"),
        quantity=1,
        item_amount=Decimal("10.00"),
    )
    return order


@pytest.fixture
def pending_review(customer, paid_order, sku):
    return Review.objects.create(
        order=paid_order,
        user=customer,
        product=sku.product,
        sku=sku,
        rating=5,
        content="面料不错",
        status=Review.Status.PENDING,
    )


def _range_params(days: int = 7) -> dict:
    today = timezone.localtime().date()
    return {
        "start": (today - timedelta(days=days)).isoformat(),
        "end": today.isoformat(),
    }


# ---------------------------------------------------------------------------
# T2.2 写入与脱敏
# ---------------------------------------------------------------------------
def test_sanitize_masks_sensitive_and_drops_unlisted_fields():
    changes = sanitize_changes(
        "product",
        {"name": "旧名称", "password": "plain-secret", "unknown_field": 1},
        {"name": "新名称", "phone": "13800138000"},
    )

    assert changes == {
        "before": {"name": "旧名称", "password": "***"},
        "after": {"name": "新名称", "phone": "***"},
    }


def test_record_persists_actor_snapshot(operator, product):
    log = audit.record(
        Actor(user=operator, ip="10.1.2.3", user_agent="pytest", request_id="req-1"),
        "catalog.product.publish",
        target=product,
        target_type="product",
        before={"status": Product.Status.DRAFT},
        after={"status": Product.Status.ON_SALE},
    )

    assert log.operator_id == operator.pk
    assert log.operator_name == operator.nickname or log.operator_name == operator.username
    assert log.roles == ["operator"]
    assert log.ip == "10.1.2.3"
    assert log.request_id == "req-1"
    assert log.changes["before"]["status"] == Product.Status.DRAFT


def test_audit_write_failure_rolls_back_business_change(operator, sku, actor):
    with mock.patch.object(AuditLog.objects, "create", side_effect=IntegrityError("audit down")):
        with pytest.raises(IntegrityError):
            catalog_services.adjust_stock(sku.public_id, 5, operator=operator, actor=actor)

    sku.refresh_from_db()
    assert sku.stock == 10
    assert StockLog.objects.count() == 0


# ---------------------------------------------------------------------------
# T2.3 各业务域写操作接入
# ---------------------------------------------------------------------------
def test_catalog_publish_and_stock_change_are_audited(operator, product, sku, actor):
    catalog_services.publish_product(product.public_id, operator=operator, actor=actor)
    catalog_services.adjust_stock(sku.public_id, 3, reason="补货", operator=operator, actor=actor)

    publish_log = AuditLog.objects.get(action="catalog.product.publish")
    assert publish_log.target_public_id == product.public_id
    assert publish_log.changes["before"]["status"] == Product.Status.DRAFT
    assert publish_log.changes["after"]["status"] == Product.Status.ON_SALE

    stock_log = AuditLog.objects.get(action="catalog.sku.stock_change")
    assert stock_log.changes["before"]["stock_before"] == 10
    assert stock_log.changes["after"]["stock_after"] == 13


def test_cms_page_publish_is_audited(operator, actor):
    section = CmsSection.objects.create(name="审计栏目", slug="audit-section")
    page = CmsPage.objects.create(section=section, slug="audit-page", title="审计页面")

    cms_services.change_page_status(page.public_id, "PUBLISH", operator=operator, actor=actor)

    log = AuditLog.objects.get(action="cms.page.publish")
    assert log.target_type == "page"
    assert log.changes["before"]["status"] == CmsPage.Status.DRAFT
    assert log.changes["after"]["status"] == CmsPage.Status.PUBLISHED


def test_coupon_create_and_disable_are_audited(operator, actor):
    now = timezone.now()
    coupon = coupon_services.create_coupon(
        operator,
        {
            "name": "审计满减券",
            "coupon_type": "FIXED",
            "value": Decimal("5.00"),
            "min_amount": Decimal("50.00"),
            "total_quantity": 100,
            "per_user_limit": 1,
            "scope_type": "ALL",
            "valid_from": now - timedelta(days=1),
            "valid_to": now + timedelta(days=7),
            "status": "ACTIVE",
        },
        actor=actor,
    )
    coupon_services.update_coupon(operator, coupon.public_id, {"status": "STOPPED"}, actor=actor)

    assert AuditLog.objects.filter(action="coupons.coupon.create").exists()
    disable_log = AuditLog.objects.get(action="coupons.coupon.disable")
    assert disable_log.changes["before"]["status"] == "ACTIVE"
    assert disable_log.changes["after"]["status"] == "STOPPED"


def test_review_approve_is_audited(operator, pending_review, actor):
    review_services.approve_review(operator, pending_review.public_id, actor=actor)

    log = AuditLog.objects.get(action="reviews.review.approve")
    assert log.target_public_id == pending_review.public_id
    assert log.changes["after"]["status"] == Review.Status.APPROVED


def test_order_ship_is_audited(operator, paid_order, actor):
    order_services.ship_order(paid_order.order_no, " SF9988 ", operator, actor=actor)

    log = AuditLog.objects.get(action="orders.order.ship")
    assert log.target_public_id == paid_order.order_no
    assert log.changes["after"]["tracking_no"] == "SF9988"
    assert log.changes["after"]["status"] == Order.Status.SHIPPED


def test_support_assign_and_close_are_audited(customer, support, actor):
    conversation, _ = support_services.create_conversation(customer)
    support_actor = Actor(user=support, ip="10.1.2.4", request_id="req-support")

    support_services.assign_conversation(support, conversation.public_id, actor=support_actor)
    support_services.close_conversation(support, conversation.public_id, actor=support_actor)

    assign_log = AuditLog.objects.get(action="support.conversation.assign")
    assert assign_log.changes["before"]["status"] == "WAITING"
    assert assign_log.changes["after"]["status"] == "ACTIVE"

    close_log = AuditLog.objects.get(action="support.conversation.close")
    assert close_log.changes["before"]["status"] == "ACTIVE"
    assert close_log.changes["after"]["status"] == "CLOSED"


# ---------------------------------------------------------------------------
# T2.4 / V2-5 查询接口与权限
# ---------------------------------------------------------------------------
def test_audit_list_requires_time_range(admin_user, client):
    client.force_authenticate(user=admin_user)

    response = client.get(AUDIT_URL)

    assert response.status_code == 400
    assert response.json()["code"] == "COMMON_VALIDATION_ERROR"


def test_audit_list_supports_filters_and_permissions(admin_user, operator, product, client, actor):
    audit.record(
        actor,
        "catalog.product.publish",
        target=product,
        target_type="product",
        before={"status": "DRAFT"},
        after={"status": "ON_SALE"},
    )

    client.force_authenticate(user=operator)
    assert client.get(AUDIT_URL, _range_params()).status_code == 403

    client.force_authenticate(user=admin_user)
    body = client.get(AUDIT_URL, {**_range_params(), "action": "catalog.product.publish"}).json()
    assert body["count"] == 1
    assert body["results"][0]["target_type"] == "product"
    assert "changes" not in body["results"][0]

    missed = client.get(AUDIT_URL, {**_range_params(), "action": "orders.order.ship"}).json()
    assert missed["count"] == 0


def test_audit_detail_returns_changes(admin_user, operator, product, client, actor):
    log = audit.record(
        actor,
        "catalog.product.publish",
        target=product,
        target_type="product",
        before={"status": "DRAFT", "phone": "13800138000"},
        after={"status": "ON_SALE"},
    )

    client.force_authenticate(user=admin_user)
    detail = client.get(f"{AUDIT_URL}{log.public_id}/").json()

    assert detail["public_id"] == log.public_id
    assert detail["changes"]["before"]["phone"] == "***"
    assert detail["changes"]["after"]["status"] == "ON_SALE"

    client.force_authenticate(user=operator)
    assert client.get(f"{AUDIT_URL}{log.public_id}/").status_code == 403


# ---------------------------------------------------------------------------
# T2.6 / V2-6 拒绝访问日志
# ---------------------------------------------------------------------------
def test_denied_requests_are_logged_without_database_rows(operator, client):
    client.force_authenticate(user=operator)
    with mock.patch("apps.common.exceptions.admin_logger") as logger:
        response = client.get(AUDIT_URL, _range_params())

    assert response.status_code == 403
    assert AuditLog.objects.count() == 0
    logger.info.assert_called_once()
    extra = logger.info.call_args.kwargs["extra"]
    assert extra["action"] == "console.access_denied"
    assert extra["path"] == AUDIT_URL
    assert extra["user_public_id"] == operator.public_id
    assert extra["ip"]
    assert extra["request_id"]


def test_anonymous_request_is_logged_as_401(client):
    with mock.patch("apps.common.exceptions.admin_logger") as logger:
        response = client.get(AUDIT_URL, _range_params())

    assert response.status_code == 401
    assert AuditLog.objects.count() == 0
    extra = logger.info.call_args.kwargs["extra"]
    assert extra["user_public_id"] is None


# ---------------------------------------------------------------------------
# T2.7 / V2-7 留存归档
# ---------------------------------------------------------------------------
def test_archive_audit_logs_archives_before_delete(settings, actor, product):
    settings.CONSOLE_AUDIT_RETENTION_DAYS = 30
    log = audit.record(actor, "catalog.product.publish", target=product, target_type="product")
    AuditLog.objects.filter(pk=log.pk).update(created_at=timezone.now() - timedelta(days=60))

    with mock.patch("apps.console.tasks.default_storage") as storage:
        deleted = archive_audit_logs()

    assert deleted == 1
    storage.save.assert_called_once()
    assert not AuditLog.objects.filter(pk=log.pk).exists()

    with mock.patch("apps.console.tasks.default_storage") as storage:
        assert archive_audit_logs() == 0
    storage.save.assert_not_called()


def test_admin_role_can_view_audit_menu(admin_user):
    from apps.console.menu import build_menu

    keys = [node["key"] for node in build_menu(admin_user)]

    assert "audit-logs" in keys


def test_operator_without_permission_has_no_audit_menu(operator):
    from apps.console.menu import build_menu

    grant(operator, "console.view_dashboard")

    keys = [node["key"] for node in build_menu(operator)]

    assert "audit-logs" not in keys
