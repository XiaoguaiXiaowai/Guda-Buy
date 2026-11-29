"""C4 管理端订单：详情、退款、批量发货、地址脱敏与审计。"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db.models import F
from django.utils import timezone

from apps.catalog.models import Sku
from apps.console.models import AuditLog
from apps.coupons.models import Coupon, UserCoupon
from apps.orders.models import Order
from apps.orders.tests.conftest import build_order

pytestmark = pytest.mark.django_db


def _detail_url(order_no):
    return f"/api/v1/admin/orders/{order_no}/"


def _refund_url(order_no):
    return f"/api/v1/admin/orders/{order_no}/refund/"


BATCH_URL = "/api/v1/admin/orders/batch/"


def test_order_detail_requires_console_permission(client, auth_client, user, address, sku):
    order = build_order(user, address, sku)

    assert client.get(_detail_url(order.order_no)).status_code == 401
    assert auth_client.get(_detail_url(order.order_no)).status_code == 403


def test_order_detail_returns_full_sections_for_operator(operator_client, user, address, sku):
    order = build_order(user, address, sku, status=Order.Status.PAID)

    response = operator_client.get(_detail_url(order.order_no))

    assert response.status_code == 200
    body = response.data
    assert body["order_no"] == order.order_no
    assert body["user"]["username"] == "order_user"
    assert body["items"][0]["product_name"] == sku.product.name
    assert body["payments"][0]["payment_no"] == order.payments.first().payment_no
    assert body["status_logs"]
    assert body["address"]["detail"] == address.detail
    assert body["address"]["phone"] == address.phone


def test_order_detail_masks_address_for_support(support_client, user, address, sku):
    order = build_order(user, address, sku, status=Order.Status.PAID)

    response = support_client.get(_detail_url(order.order_no))

    assert response.status_code == 200
    assert response.data["address"]["phone"] == "138****8000"
    assert response.data["address"]["detail"] == "****"
    assert response.data["address"]["province"] == address.province


def test_order_detail_unknown_returns_404(operator_client):
    response = operator_client.get(_detail_url("GD-NOT-EXISTS"))

    assert response.status_code == 404
    assert response.data["code"] == "ORDER_NOT_FOUND"


def test_operator_refunds_paid_order_and_restores_stock(
    operator_client, operator_user, user, address, sku
):
    order = build_order(user, address, sku, status=Order.Status.PAID, quantity=2)
    # 模拟支付成功已扣减库存
    Sku.objects.filter(pk=sku.pk).update(stock=F("stock") - 2)
    sku.refresh_from_db()
    assert sku.stock == 8

    response = operator_client.post(
        _refund_url(order.order_no), {"reason": "商品破损"}, format="json"
    )

    assert response.status_code == 200
    assert response.data["status"] == Order.Status.REFUNDED
    order.refresh_from_db()
    sku.refresh_from_db()
    assert order.status == Order.Status.REFUNDED
    assert sku.stock == 10
    log = order.status_logs.last()
    assert log.to_status == Order.Status.REFUNDED
    assert "商品破损" in log.remark
    assert log.operator == operator_user

    audit = AuditLog.objects.get(action="orders.order.refund", target_public_id=order.order_no)
    assert audit.changes["before"]["status"] == Order.Status.PAID
    assert audit.changes["after"]["status"] == Order.Status.REFUNDED
    assert audit.changes["after"]["reason"] == "商品破损"


def test_refund_restores_used_coupon(operator_client, user, address, sku):
    order = build_order(user, address, sku, status=Order.Status.PAID)
    now = timezone.now()
    coupon = Coupon.objects.create(
        name="退款测试券",
        coupon_type=Coupon.Type.FIXED,
        value=Decimal("10.00"),
        min_amount=Decimal("50.00"),
        total_quantity=10,
        per_user_limit=1,
        valid_from=now - timedelta(days=1),
        valid_to=now + timedelta(days=7),
        status=Coupon.Status.ACTIVE,
    )
    user_coupon = UserCoupon.objects.create(
        user=user,
        coupon=coupon,
        status=UserCoupon.Status.USED,
        expires_at=now + timedelta(days=7),
        used_at=now,
        order=order,
    )

    response = operator_client.post(
        _refund_url(order.order_no), {"reason": "七天无理由"}, format="json"
    )

    assert response.status_code == 200
    user_coupon.refresh_from_db()
    assert user_coupon.status == UserCoupon.Status.UNUSED
    assert user_coupon.order is None


def test_refund_rejects_invalid_status_and_repeat(operator_client, user, address, sku):
    pending = build_order(user, address, sku, status=Order.Status.PENDING_PAYMENT)
    conflict = operator_client.post(
        _refund_url(pending.order_no), {"reason": "未支付"}, format="json"
    )
    assert conflict.status_code == 409
    assert conflict.data["code"] == "ORDER_STATUS_CONFLICT"

    paid = build_order(user, address, sku, status=Order.Status.PAID)
    assert (
        operator_client.post(
            _refund_url(paid.order_no), {"reason": "第一次退款"}, format="json"
        ).status_code
        == 200
    )
    repeat = operator_client.post(_refund_url(paid.order_no), {"reason": "重复退款"}, format="json")
    assert repeat.status_code == 409
    assert repeat.data["code"] == "ORDER_ALREADY_REFUNDED"


def test_refund_reason_is_required(operator_client, user, address, sku):
    order = build_order(user, address, sku, status=Order.Status.PAID)

    response = operator_client.post(_refund_url(order.order_no), {"reason": " "}, format="json")

    assert response.status_code == 400


def test_support_cannot_refund_or_batch_ship(support_client, user, address, sku):
    order = build_order(user, address, sku, status=Order.Status.PAID)

    refund = support_client.post(_refund_url(order.order_no), {"reason": "客服越权"}, format="json")
    batch = support_client.post(
        BATCH_URL,
        {"action": "ship", "ids": [order.order_no], "params": {"tracking_no": "SF123456"}},
        format="json",
    )

    assert refund.status_code == 403
    assert batch.status_code == 403


def test_batch_ship_allows_partial_success(operator_client, user, address, sku):
    first = build_order(user, address, sku, status=Order.Status.PAID)
    second = build_order(user, address, sku, status=Order.Status.PAID)
    invalid = build_order(user, address, sku, status=Order.Status.PENDING_PAYMENT)

    response = operator_client.post(
        BATCH_URL,
        {
            "action": "ship",
            "ids": [first.order_no, invalid.order_no, second.order_no],
            "params": {"tracking_no": "SF1234567890"},
        },
        format="json",
    )

    assert response.status_code == 200
    assert response.data["succeeded"] == [first.order_no, second.order_no]
    assert response.data["failed"] == [
        {
            "id": invalid.order_no,
            "code": "ORDER_STATUS_CONFLICT",
            "message": "仅已支付订单可发货",
        }
    ]
    first.refresh_from_db()
    second.refresh_from_db()
    invalid.refresh_from_db()
    assert first.status == Order.Status.SHIPPED
    assert second.status == Order.Status.SHIPPED
    assert invalid.status == Order.Status.PENDING_PAYMENT

    audits = AuditLog.objects.filter(action="orders.order.ship")
    assert audits.count() == 2
    assert len({audit.request_id for audit in audits}) == 1


def test_batch_over_limit_returns_422_without_changes(operator_client, user, address, sku):
    order = build_order(user, address, sku, status=Order.Status.PAID)
    ids = [order.order_no] + [f"GD-FAKE-{index}" for index in range(100)]

    response = operator_client.post(
        BATCH_URL,
        {"action": "ship", "ids": ids, "params": {"tracking_no": "SF123456"}},
        format="json",
    )

    assert response.status_code == 422
    assert response.data["code"] == "ORDER_BATCH_LIMIT_EXCEEDED"
    order.refresh_from_db()
    assert order.status == Order.Status.PAID
    assert not AuditLog.objects.filter(action="orders.order.ship").exists()
