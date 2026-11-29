"""C1 管理端权限矩阵回归（T1.7 / V1-3）。

覆盖 7 域管理端接口在匿名 / 会员 / 客服 / 运营下的 200/401/403/404 期望，
确保"能看就能改"不再出现。
"""

import pytest

from apps.console.tests.conftest import grant

pytestmark = pytest.mark.django_db

WRITE_PERMS = (
    "catalog.add_product",
    "catalog.change_product",
    "catalog.delete_product",
    "catalog.add_category",
    "catalog.change_category",
    "catalog.delete_category",
    "catalog.change_stock",
    "cms.change_page",
    "cms.publish_page",
    "cms.change_banner",
    "cms.change_announcement",
    "coupons.add_coupon",
    "coupons.change_coupon",
    "reviews.approve_review",
    "orders.ship_order",
)


@pytest.fixture
def operator_writer(operator):
    grant(operator, *WRITE_PERMS)
    return operator


READ_CASES = [
    ("/api/v1/admin/categories/", "operator", 200),
    ("/api/v1/admin/categories/", "support", 403),
    ("/api/v1/admin/categories/", "customer", 403),
    ("/api/v1/admin/categories/", None, 401),
    ("/api/v1/admin/products/", "operator", 200),
    ("/api/v1/admin/products/", "support", 403),
    ("/api/v1/admin/cms/pages/", "operator", 200),
    ("/api/v1/admin/cms/pages/", "support", 403),
    ("/api/v1/admin/coupons/", "operator", 200),
    ("/api/v1/admin/coupons/", "support", 403),
    ("/api/v1/admin/reviews/", "operator", 200),
    ("/api/v1/admin/reviews/", "support", 403),
    ("/api/v1/admin/support/conversations/", "support", 200),
    ("/api/v1/admin/support/conversations/", "operator", 403),
    ("/api/v1/admin/orders/", "support", 200),
    ("/api/v1/admin/orders/", "operator", 200),
    ("/api/v1/admin/payments/", "operator", 200),
    ("/api/v1/admin/payments/", "support", 403),
]


@pytest.mark.parametrize(("path", "user_fixture", "expected"), READ_CASES)
def test_admin_read_matrix(client, request, path, user_fixture, expected):
    if user_fixture is not None:
        client.force_authenticate(user=request.getfixturevalue(user_fixture))

    assert client.get(path).status_code == expected


def test_operator_can_create_category_but_support_and_member_cannot(
    client, operator_writer, support, customer
):
    client.force_authenticate(user=operator_writer)
    assert (
        client.post("/api/v1/admin/categories/", {"name": "矩阵分类"}, format="json").status_code
        == 201
    )

    client.force_authenticate(user=support)
    assert (
        client.post("/api/v1/admin/categories/", {"name": "客服越权"}, format="json").status_code
        == 403
    )

    client.force_authenticate(user=customer)
    assert (
        client.post("/api/v1/admin/categories/", {"name": "会员越权"}, format="json").status_code
        == 403
    )


def test_support_is_read_only_on_catalog(client, support):
    client.force_authenticate(user=support)

    assert client.post("/api/v1/admin/products/", {}, format="json").status_code == 403
    assert client.post("/api/v1/admin/products/not-exist/publish/").status_code == 403
    assert client.patch("/api/v1/admin/skus/not-exist/stock/", {"change": 1}).status_code == 403


def test_support_is_read_only_on_cms_and_coupons(client, support):
    client.force_authenticate(user=support)

    assert client.post("/api/v1/admin/cms/pages/not-exist/publish/").status_code == 403
    assert client.post("/api/v1/admin/coupons/", {}, format="json").status_code == 403
    assert client.patch("/api/v1/admin/coupons/not-exist/", {}).status_code == 403


def test_support_is_read_only_on_reviews_and_orders(client, support):
    client.force_authenticate(user=support)

    assert client.post("/api/v1/admin/reviews/not-exist/approve/").status_code == 403
    assert (
        client.post(
            "/api/v1/admin/orders/NOT-EXIST-1/ship/", {"tracking_no": "SF12345"}, format="json"
        ).status_code
        == 403
    )


def test_operator_write_passes_permission_and_reaches_business_layer(client, operator_writer):
    client.force_authenticate(user=operator_writer)

    # 权限通过后由业务层返回 404（对象不存在），证明未在权限层被误拦
    assert (
        client.patch(
            "/api/v1/admin/skus/not-exist/stock/", {"change": 1}, format="json"
        ).status_code
        == 404
    )
    assert client.post("/api/v1/admin/cms/pages/not-exist/publish/").status_code == 404
    assert client.post("/api/v1/admin/reviews/not-exist/approve/").status_code == 404
    assert (
        client.post(
            "/api/v1/admin/orders/NOT-EXIST-1/ship/", {"tracking_no": "SF12345"}, format="json"
        ).status_code
        == 404
    )


def test_operator_cannot_assign_support_conversation(client, operator_writer):
    client.force_authenticate(user=operator_writer)

    assert client.post("/api/v1/admin/support/conversations/not-exist/assign/").status_code == 403
