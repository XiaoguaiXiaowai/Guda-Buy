import pytest
from django.contrib.auth.models import Permission

from apps.accounts.models import User
from apps.console.menu import build_menu

pytestmark = pytest.mark.django_db


def keys(nodes):
    return [node["key"] for node in nodes]


def test_operator_menu_excludes_audit_and_user_sections(operator):
    menus = build_menu(operator)

    assert keys(menus) == [
        "dashboard",
        "orders",
        "payments",
        "catalog",
        "cms",
        "coupons",
        "reviews",
    ]
    catalog = next(node for node in menus if node["key"] == "catalog")
    assert keys(catalog["children"]) == ["products", "categories"]


def test_support_menu_only_contains_permitted_sections(support):
    menus = build_menu(support)

    # C5 起客服具备 accounts.view_user，可见用户管理（只读）
    assert keys(menus) == ["dashboard", "orders", "support", "users"]


def test_superuser_sees_full_menu(admin_user):
    menus = build_menu(admin_user)

    assert keys(menus) == [
        "dashboard",
        "orders",
        "payments",
        "catalog",
        "cms",
        "coupons",
        "reviews",
        "support",
        "audit-logs",
        "users",
        "roles",
    ]


def test_empty_group_is_removed(customer):
    menus = build_menu(customer)
    assert menus == []


def test_partial_group_keeps_visible_children_only(operator):
    operator.groups.clear()
    operator.user_permissions.clear()
    operator.user_permissions.add(
        Permission.objects.get(content_type__app_label="catalog", codename="view_product")
    )
    menus = build_menu(operator)

    catalog = next(node for node in menus if node["key"] == "catalog")
    assert keys(catalog["children"]) == ["products"]


def test_console_user_without_permissions_gets_nothing(db):
    user = User.objects.create_user(
        username="console_plain",
        email="console_plain@example.com",
        password="Passw0rd123",
    )
    assert build_menu(user) == []
