import pytest
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command

pytestmark = pytest.mark.django_db


def permissions_of(role):
    group = Group.objects.get(name=role)
    return {f"{perm.content_type.app_label}.{perm.codename}" for perm in group.permissions.all()}


def test_init_roles_is_idempotent():
    call_command("init_roles", verbosity=0)
    first = {role: permissions_of(role) for role in ("customer", "support", "operator", "admin")}

    call_command("init_roles", verbosity=0)
    second = {role: permissions_of(role) for role in ("customer", "support", "operator", "admin")}

    assert first == second


def test_init_roles_grants_console_permissions():
    call_command("init_roles", verbosity=0)

    support = permissions_of("support")
    operator = permissions_of("operator")
    admin = permissions_of("admin")

    assert "console.view_dashboard" in support
    assert "support.view_conversation" in support
    assert "console.export_data" not in support
    assert {"console.view_dashboard", "console.export_data"} <= operator
    assert "console.view_auditlog" not in operator
    assert {"console.view_dashboard", "console.view_auditlog", "console.export_data"} <= admin
    assert "accounts.change_user_role" in admin


def test_console_permissions_are_persisted():
    call_command("init_roles", verbosity=0)

    codes = set(
        Permission.objects.filter(content_type__app_label="console").values_list(
            "codename", flat=True
        )
    )
    assert {"view_dashboard", "view_auditlog", "export_data"} <= codes
