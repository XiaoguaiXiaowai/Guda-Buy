import pytest
from django.contrib.auth.models import Group, Permission
from rest_framework.test import APIClient

from apps.accounts.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


def grant(user, *permission_codes):
    for code in permission_codes:
        app_label, codename = code.split(".", 1)
        user.user_permissions.add(
            Permission.objects.get(content_type__app_label=app_label, codename=codename)
        )
    return user


def make_role_user(*, username, role, permission_codes=()):
    group, _ = Group.objects.get_or_create(name=role)
    user = User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="Passw0rd123",
    )
    user.groups.add(group)
    grant(user, *permission_codes)
    return user


@pytest.fixture
def customer():
    return User.objects.create_user(
        username="console_customer",
        email="console_customer@example.com",
        password="Passw0rd123",
    )


@pytest.fixture
def operator():
    return make_role_user(
        username="console_operator",
        role="operator",
        permission_codes=(
            "console.view_dashboard",
            "console.export_data",
            "catalog.view_product",
            "catalog.view_category",
            "cms.view_page",
            "coupons.view_coupon",
            "reviews.view_review",
            "orders.view_all_order",
            "payments.view_payment",
        ),
    )


@pytest.fixture
def support():
    return make_role_user(
        username="console_support",
        role="support",
        permission_codes=(
            "console.view_dashboard",
            "support.view_conversation",
            "orders.view_all_order",
            "accounts.view_user",
        ),
    )


@pytest.fixture
def admin_user():
    return User.objects.create_superuser(
        username="console_admin",
        email="console_admin@example.com",
        password="Passw0rd123",
    )
