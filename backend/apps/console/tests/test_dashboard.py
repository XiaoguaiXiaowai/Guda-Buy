from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Category, Product, Sku
from apps.console import selectors
from apps.console.tests.conftest import make_role_user
from apps.orders.models import Order
from apps.reviews.models import Review
from apps.support.models import SupportConversation

pytestmark = pytest.mark.django_db

DASHBOARD_URL = "/api/v1/admin/dashboard/summary/"
METRIC_KEYS = {
    "today_orders",
    "today_gmv",
    "pending_shipment",
    "pending_reviews",
    "open_conversations",
    "low_stock",
    "new_users",
}


@pytest.fixture(autouse=True)
def clear_dashboard_cache():
    cache.clear()
    yield
    cache.clear()


def make_order(
    user,
    order_no,
    *,
    status=Order.Status.PAID,
    payable="100.00",
    created_at=None,
    paid_at=None,
    is_deleted=False,
):
    now = timezone.now()
    order = Order.objects.create(
        order_no=order_no,
        user=user,
        status=status,
        items_amount=Decimal(payable),
        payable_amount=Decimal(payable),
        pay_expires_at=now + timedelta(hours=1),
        address_public_id=f"addr-{order_no}",
        paid_at=paid_at,
        is_deleted=is_deleted,
    )
    if created_at is not None:
        Order.objects.filter(pk=order.pk).update(created_at=created_at)
        order.refresh_from_db()
    return order


def make_review(user, order, product, sku, *, status=Review.Status.PENDING, is_deleted=False):
    return Review.objects.create(
        order=order,
        user=user,
        product=product,
        sku=sku,
        rating=5,
        content="仪表盘测试评价",
        status=status,
        is_deleted=is_deleted,
    )


def make_product(name, *, status=Product.Status.ON_SALE):
    category = Category.objects.create(name=f"{name}分类")
    return Product.objects.create(
        category=category,
        name=name,
        status=status,
        price_min=Decimal("10.00"),
        price_max=Decimal("10.00"),
    )


def make_sku(product, sku_code, stock, *, status=Sku.Status.ON_SALE, is_deleted=False):
    return Sku.objects.create(
        product=product,
        sku_code=sku_code,
        spec_text="默认",
        sale_price=Decimal("10.00"),
        stock=stock,
        status=status,
        is_deleted=is_deleted,
    )


def test_dashboard_metrics_match_known_data(customer, operator):
    now = timezone.now()
    yesterday = now - timedelta(days=1)

    # 今日订单：已支付、已取消、已退款各 1 单；已删除订单与昨日订单不计入
    make_order(operator, "DASH-PAID", status=Order.Status.PAID, payable="120.00", paid_at=now)
    make_order(operator, "DASH-CANCELLED", status=Order.Status.CANCELLED, payable="50.00")
    make_order(
        operator, "DASH-REFUNDED", status=Order.Status.REFUNDED, payable="60.00", paid_at=now
    )
    make_order(
        operator,
        "DASH-YEST-ORDER",
        status=Order.Status.COMPLETED,
        payable="80.00",
        created_at=yesterday,
        paid_at=yesterday,
    )
    make_order(
        operator,
        "DASH-DELETED",
        status=Order.Status.PAID,
        payable="999.00",
        paid_at=now,
        is_deleted=True,
    )

    # 评价：2 条待审核、1 条已通过、1 条已删除待审核
    product = make_product("评价商品")
    sku = make_sku(product, "DASH-REVIEW-SKU", 100)
    for index, status in enumerate(
        [Review.Status.PENDING, Review.Status.PENDING, Review.Status.APPROVED]
    ):
        order = make_order(
            operator,
            f"DASH-REVIEW-{index}",
            status=Order.Status.COMPLETED,
            created_at=yesterday,
            paid_at=yesterday,
        )
        make_review(operator, order, product, sku, status=status)
    deleted_review_order = make_order(
        operator,
        "DASH-REVIEW-DELETED",
        status=Order.Status.COMPLETED,
        created_at=yesterday,
        paid_at=yesterday,
    )
    make_review(
        operator,
        deleted_review_order,
        product,
        sku,
        status=Review.Status.PENDING,
        is_deleted=True,
    )

    # 会话：待接入、进行中、已关闭、已删除待接入
    SupportConversation.objects.create(user=customer, status=SupportConversation.Status.WAITING)
    SupportConversation.objects.create(user=customer, status=SupportConversation.Status.ACTIVE)
    SupportConversation.objects.create(user=customer, status=SupportConversation.Status.CLOSED)
    SupportConversation.objects.create(
        user=customer, status=SupportConversation.Status.WAITING, is_deleted=True
    )

    # 低库存：阈值 5，仅在售商品 + 在售 SKU 计入
    on_sale_product = make_product("低库存商品")
    make_sku(on_sale_product, "DASH-STOCK-LOW", 5)
    make_sku(on_sale_product, "DASH-STOCK-OK", 6)
    make_sku(on_sale_product, "DASH-STOCK-OFF", 1, status=Sku.Status.OFF_SALE)
    make_sku(on_sale_product, "DASH-STOCK-DELETED", 1, is_deleted=True)
    draft_product = make_product("草稿商品", status=Product.Status.DRAFT)
    make_sku(draft_product, "DASH-STOCK-DRAFT", 1)

    metrics = selectors.dashboard_metrics()

    assert metrics["today_orders"] == 3
    assert metrics["today_gmv"] == "120.00"
    assert metrics["pending_shipment"] == 1
    assert metrics["pending_reviews"] == 2
    assert metrics["open_conversations"] == 2
    assert metrics["low_stock"] == 1
    assert (
        metrics["new_users"]
        == User.objects.filter(
            is_deleted=False,
            is_staff=False,
            created_at__gte=selectors._today_range()[0],
            created_at__lt=selectors._today_range()[1],
        ).count()
    )


def test_new_users_excludes_yesterday_and_staff(db):
    before = selectors.dashboard_metrics()["new_users"]
    User.objects.create_user(
        username="dash_new_customer", email="dash_new_customer@example.com", password="Passw0rd123"
    )
    old_user = User.objects.create_user(
        username="dash_old_customer", email="dash_old_customer@example.com", password="Passw0rd123"
    )
    User.objects.filter(pk=old_user.pk).update(created_at=timezone.now() - timedelta(days=1))
    User.objects.create_user(
        username="dash_new_staff",
        email="dash_new_staff@example.com",
        password="Passw0rd123",
        is_staff=True,
    )

    assert selectors.dashboard_metrics()["new_users"] == before + 1


def test_dashboard_todos_follow_permissions(operator, support, customer):
    now = timezone.now()
    product = make_product("待办商品")
    make_sku(product, "DASH-TODO-SKU", 1)
    order = make_order(
        operator,
        "DASH-TODO-ORDER",
        status=Order.Status.COMPLETED,
        created_at=now - timedelta(days=1),
        paid_at=now - timedelta(days=1),
    )
    make_review(operator, order, product, product.skus.first())
    SupportConversation.objects.create(user=customer, status=SupportConversation.Status.WAITING)
    metrics = selectors.dashboard_metrics()

    operator_todos = selectors.dashboard_todos(metrics, operator)
    support_todos = selectors.dashboard_todos(metrics, support)

    assert [item["key"] for item in operator_todos] == ["pending_reviews", "low_stock"]
    assert [item["key"] for item in support_todos] == ["open_conversations"]
    assert all(item["count"] > 0 and item["path"].startswith("/admin/") for item in operator_todos)


def test_dashboard_summary_is_cached(monkeypatch, operator):
    calls = {"count": 0}
    original = selectors.dashboard_metrics

    def counted_metrics():
        calls["count"] += 1
        return original()

    monkeypatch.setattr(selectors, "dashboard_metrics", counted_metrics)

    first = selectors.get_dashboard_summary(operator)
    second = selectors.get_dashboard_summary(operator)

    assert calls["count"] == 1
    assert first["generated_at"] == second["generated_at"]


@override_settings(CONSOLE_DASHBOARD_CACHE_SECONDS=0)
def test_dashboard_summary_recomputes_when_cache_disabled(monkeypatch, operator):
    calls = {"count": 0}
    original = selectors.dashboard_metrics

    def counted_metrics():
        calls["count"] += 1
        return original()

    monkeypatch.setattr(selectors, "dashboard_metrics", counted_metrics)

    selectors.get_dashboard_summary(operator)
    selectors.get_dashboard_summary(operator)

    assert calls["count"] == 2


def test_cache_key_differs_by_role(operator, support, admin_user):
    assert selectors.dashboard_cache_key(operator) != selectors.dashboard_cache_key(support)
    assert "operator" in selectors.dashboard_cache_key(operator)
    assert "superuser" in selectors.dashboard_cache_key(admin_user)


def test_dashboard_api_returns_metrics(client, operator):
    client.force_authenticate(operator)
    response = client.get(DASHBOARD_URL)

    assert response.status_code == 200
    body = response.json()
    assert set(body["metrics"]) == METRIC_KEYS
    assert body["generated_at"]
    assert isinstance(body["todos"], list)


def test_dashboard_api_requires_dashboard_permission(db):
    user = make_role_user(username="dash_no_perm", role="operator")
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(DASHBOARD_URL)

    assert response.status_code == 403
    assert response.json()["code"] == "CONSOLE_FORBIDDEN"


def test_dashboard_api_rejects_customer_and_anonymous(client, customer):
    client.force_authenticate(customer)
    forbidden = client.get(DASHBOARD_URL)
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "CONSOLE_FORBIDDEN"

    anonymous = APIClient().get(DASHBOARD_URL)
    assert anonymous.status_code == 401
