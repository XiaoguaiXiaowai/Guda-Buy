import pytest
from rest_framework.test import APIClient

from apps.console.tests.conftest import make_role_user

pytestmark = pytest.mark.django_db

ME_URL = "/api/v1/admin/me/"


def test_anonymous_gets_401(client):
    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_TOKEN_INVALID"


def test_customer_gets_console_forbidden(client, customer):
    client.force_authenticate(user=customer)
    response = client.get(ME_URL)

    assert response.status_code == 403
    assert response.json()["code"] == "CONSOLE_FORBIDDEN"


def test_operator_snapshot_contains_permissions_and_menus(client, operator):
    client.force_authenticate(user=operator)
    response = client.get(ME_URL)

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["public_id"] == operator.public_id
    assert body["user"]["roles"] == ["operator"]
    assert "console.view_dashboard" in body["permissions"]
    assert "catalog.view_product" in body["permissions"]
    assert [menu["key"] for menu in body["menus"]] == [
        "dashboard",
        "orders",
        "payments",
        "catalog",
        "cms",
        "coupons",
        "reviews",
    ]


def test_superuser_snapshot_returns_all_permissions(client, admin_user):
    client.force_authenticate(user=admin_user)
    body = client.get(ME_URL).json()

    assert "console.view_auditlog" in body["permissions"]
    assert "console.export_data" in body["permissions"]
    assert "accounts.change_user_role" in body["permissions"]


def test_console_role_without_menu_permissions_gets_menu_empty(db):
    user = make_role_user(username="console_empty_role", role="operator")
    client = APIClient()
    client.force_authenticate(user=user)

    response = client.get(ME_URL)

    assert response.status_code == 403
    assert response.json()["code"] == "CONSOLE_MENU_EMPTY"
