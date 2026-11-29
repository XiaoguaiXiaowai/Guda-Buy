"""C4 管理端支付详情：权限与字段口径。"""

import pytest

from apps.payments.models import Payment
from apps.payments.tests.conftest import make_order

pytestmark = pytest.mark.django_db


def _detail_url(payment_no):
    return f"/api/v1/admin/payments/{payment_no}/"


def test_operator_reads_payment_detail(operator_client, user, address, sku):
    order = make_order(user, address, sku)
    payment = order.payments.get()

    response = operator_client.get(_detail_url(payment.payment_no))

    assert response.status_code == 200
    body = response.data
    assert body["payment_no"] == payment.payment_no
    assert body["order_no"] == order.order_no
    assert body["amount"] == "198.00"
    assert body["status"] == Payment.Status.PENDING
    assert body["username"] == user.username
    assert "sign" not in body
    assert "callback_payload" not in body


def test_support_cannot_read_payment_detail(support_client, user, address, sku):
    payment = make_order(user, address, sku).payments.get()

    assert support_client.get(_detail_url(payment.payment_no)).status_code == 403


def test_payment_detail_unknown_returns_404(operator_client):
    response = operator_client.get(_detail_url("PAY-NOT-EXISTS"))

    assert response.status_code == 404
    assert response.data["code"] == "PAYMENT_NOT_FOUND"


def test_payment_detail_requires_auth(client, user, address, sku):
    payment = make_order(user, address, sku).payments.get()

    assert client.get(_detail_url(payment.payment_no)).status_code == 401
