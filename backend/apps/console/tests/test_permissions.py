import pytest
from django.contrib.auth.models import Permission
from rest_framework.test import APIRequestFactory

from apps.common.exceptions import BusinessError
from apps.console.permissions import HasConsolePermission, IsConsoleUser, is_console_user

pytestmark = pytest.mark.django_db

factory = APIRequestFactory()


class DummyView:
    required_perms = None


def make_request(user, method="GET"):
    request = factory.generic(method, "/api/v1/admin/me/")
    request.user = user
    return request


def call(permission_class, user, method="GET", required_perms=None):
    view = DummyView()
    view.required_perms = required_perms
    return permission_class().has_permission(make_request(user, method), view)


def test_is_console_user_rejects_customer(customer):
    assert is_console_user(customer) is False


def test_is_console_user_accepts_roles_and_permission_holders(operator, support, admin_user):
    assert is_console_user(operator) is True
    assert is_console_user(support) is True
    assert is_console_user(admin_user) is True


def test_is_console_user_accepts_standalone_permission(customer):
    customer.user_permissions.add(
        Permission.objects.get(content_type__app_label="catalog", codename="view_product")
    )
    assert is_console_user(customer) is True


def test_inactive_user_is_not_console_user(operator):
    operator.is_active = False
    operator.save(update_fields=["is_active"])
    assert is_console_user(operator) is False


def test_anonymous_is_console_user_returns_false():
    class Anonymous:
        is_authenticated = False

    assert is_console_user(Anonymous()) is False
    assert is_console_user(None) is False


def test_is_console_user_permission_returns_false_for_anonymous():
    class Anonymous:
        is_authenticated = False

    assert call(IsConsoleUser, Anonymous()) is False


def test_is_console_user_raises_for_customer(customer):
    with pytest.raises(BusinessError) as exc:
        call(IsConsoleUser, customer)
    assert exc.value.code == "CONSOLE_FORBIDDEN"
    assert exc.value.http_status == 403


def test_is_console_user_allows_operator(operator):
    assert call(IsConsoleUser, operator) is True


def test_has_console_permission_denies_empty_declaration(operator):
    with pytest.raises(BusinessError) as exc:
        call(HasConsolePermission, operator, required_perms=None)
    assert exc.value.code == "CONSOLE_FORBIDDEN"
    with pytest.raises(BusinessError):
        call(HasConsolePermission, operator, required_perms={})


def test_has_console_permission_accepts_tuple_and_string(operator):
    assert (
        call(
            HasConsolePermission,
            operator,
            required_perms=("catalog.view_product", "orders.view_all_order"),
        )
        is True
    )
    assert call(HasConsolePermission, operator, required_perms="catalog.view_product") is True


def test_has_console_permission_maps_http_method(operator):
    required = {
        "GET": ("catalog.view_product",),
        "POST": ("catalog.change_product",),
    }
    assert call(HasConsolePermission, operator, "GET", required) is True
    with pytest.raises(BusinessError):
        call(HasConsolePermission, operator, "POST", required)


def test_has_console_permission_denies_missing_permission(operator):
    with pytest.raises(BusinessError) as exc:
        call(HasConsolePermission, operator, required_perms=("console.view_auditlog",))
    assert exc.value.code == "CONSOLE_FORBIDDEN"


def test_has_console_permission_denies_inactive_user(operator):
    operator.is_active = False
    operator.save(update_fields=["is_active"])
    with pytest.raises(BusinessError):
        call(HasConsolePermission, operator, required_perms=("catalog.view_product",))


def test_has_console_permission_false_for_anonymous():
    class Anonymous:
        is_authenticated = False

    assert (
        call(HasConsolePermission, Anonymous(), required_perms=("catalog.view_product",)) is False
    )
