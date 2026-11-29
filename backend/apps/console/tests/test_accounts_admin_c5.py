"""C5 用户与角色管理验收用例（V5-1 ~ V5-6）。

覆盖脱敏、启停即时生效、重置密码、角色变更、自我降级与最后一个管理员保护、
角色权限编辑与审计。
"""

import pytest
from django.contrib.auth.models import Group
from django.core import mail
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.console.models import AuditLog
from apps.console.tests.conftest import make_role_user

pytestmark = pytest.mark.django_db


def set_customer_phone(customer):
    customer.set_phone("13800138000")
    customer.save(update_fields=["phone_encrypted", "phone_hash", "updated_at"])
    return customer


def ensure_roles(*names):
    """构造角色组，模拟 `init_roles` 已初始化的环境。"""
    for name in names:
        Group.objects.get_or_create(name=name)


# ---------------------------------------------------------------------------
# V5-1 用户查询与脱敏
# ---------------------------------------------------------------------------
def test_user_list_masks_phone_and_email(client, support, customer):
    set_customer_phone(customer)
    client.force_authenticate(user=support)

    response = client.get("/api/v1/admin/users/", {"search": "console_customer"})

    assert response.status_code == 200
    assert response.data["count"] == 1
    row = response.data["results"][0]
    assert row["public_id"] == customer.public_id
    assert row["phone"] == "138****8000"
    assert row["email"] == "co***@example.com"
    assert "password" not in row
    assert "phone_encrypted" not in row


def test_user_list_permission_matrix(client, request, customer, operator, support):
    cases = [(None, 401), ("customer", 403), ("operator", 403), ("support", 200)]
    for fixture_name, expected in cases:
        if fixture_name is None:
            client.force_authenticate(user=None)
        else:
            client.force_authenticate(user=request.getfixturevalue(fixture_name))
        assert client.get("/api/v1/admin/users/").status_code == expected


def test_user_detail_masks_and_returns_404(client, support, customer):
    set_customer_phone(customer)
    client.force_authenticate(user=support)

    response = client.get(f"/api/v1/admin/users/{customer.public_id}/")
    assert response.status_code == 200
    assert response.data["email"] == "co***@example.com"
    assert response.data["phone"] == "138****8000"
    assert response.data["is_superuser"] is False
    assert "gender_label" in response.data

    assert client.get("/api/v1/admin/users/not-exist/").status_code == 404


# ---------------------------------------------------------------------------
# V5-2 启停即时生效
# ---------------------------------------------------------------------------
def test_disable_user_invalidates_access_and_writes_audit(client, admin_user, customer):
    token = str(AccessToken.for_user(customer))
    client.force_authenticate(user=admin_user)

    response = client.patch(
        f"/api/v1/admin/users/{customer.public_id}/status/",
        {"is_active": False},
        format="json",
    )
    assert response.status_code == 200
    assert response.data["is_active"] is False

    customer.refresh_from_db()
    assert customer.is_active is False

    log = AuditLog.objects.filter(action="accounts.user.status").first()
    assert log is not None
    assert log.changes["before"]["is_active"] is True
    assert log.changes["after"]["is_active"] is False

    # 已签发令牌在停用后立即失效（JWTAuthentication 校验 is_active）
    probe = APIClient()
    probe.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert probe.get("/api/v1/users/me/").status_code == 401


def test_cannot_disable_self(client, admin_user):
    client.force_authenticate(user=admin_user)

    response = client.patch(
        f"/api/v1/admin/users/{admin_user.public_id}/status/",
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 422
    assert response.data["code"] == "ACCOUNTS_SELF_DISABLE_FORBIDDEN"
    admin_user.refresh_from_db()
    assert admin_user.is_active is True


def test_support_cannot_change_status(client, support, customer):
    client.force_authenticate(user=support)

    response = client.patch(
        f"/api/v1/admin/users/{customer.public_id}/status/",
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# V5-3 重置密码
# ---------------------------------------------------------------------------
def test_password_reset_sends_mail_without_leaking_password(client, admin_user, customer):
    client.force_authenticate(user=admin_user)

    response = client.post(
        f"/api/v1/admin/users/{customer.public_id}/password-reset/", format="json"
    )

    assert response.status_code == 200
    assert response.data == {"sent": True}
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [customer.email]
    assert "password" not in response.data

    log = AuditLog.objects.filter(action="accounts.user.password_reset").first()
    assert log is not None
    assert log.target_public_id == customer.public_id


# ---------------------------------------------------------------------------
# V5-4 角色变更
# ---------------------------------------------------------------------------
def test_assign_roles_and_audit_change_set(client, admin_user, customer):
    ensure_roles("operator")
    client.force_authenticate(user=admin_user)

    response = client.put(
        f"/api/v1/admin/users/{customer.public_id}/roles/",
        {"roles": ["operator"]},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["roles"] == ["operator"]
    assert list(customer.groups.values_list("name", flat=True)) == ["operator"]

    log = AuditLog.objects.filter(action="accounts.user.roles").first()
    assert log is not None
    assert log.changes["before"]["roles"] == []
    assert log.changes["after"]["roles"] == ["operator"]


def test_assign_unknown_role_is_rejected(client, admin_user, customer):
    client.force_authenticate(user=admin_user)

    response = client.put(
        f"/api/v1/admin/users/{customer.public_id}/roles/",
        {"roles": ["not-a-role"]},
        format="json",
    )

    assert response.status_code == 400


# ---------------------------------------------------------------------------
# V5-5 自我保护与最后一个管理员
# ---------------------------------------------------------------------------
def test_admin_cannot_remove_own_admin_role(client):
    ensure_roles("operator")
    group_admin = make_role_user(
        username="console_group_admin",
        role="admin",
        permission_codes=("accounts.view_user", "accounts.change_user_role"),
    )
    client.force_authenticate(user=group_admin)

    response = client.put(
        f"/api/v1/admin/users/{group_admin.public_id}/roles/",
        {"roles": ["operator"]},
        format="json",
    )

    assert response.status_code == 422
    assert response.data["code"] == "ACCOUNTS_SELF_DEMOTION_FORBIDDEN"
    assert group_admin.groups.filter(name="admin").exists()


def test_cannot_remove_last_admin(client, admin_user):
    ensure_roles("operator")
    only_admin = make_role_user(username="console_only_admin", role="admin")
    client.force_authenticate(user=admin_user)

    response = client.put(
        f"/api/v1/admin/users/{only_admin.public_id}/roles/",
        {"roles": ["operator"]},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["code"] == "ACCOUNTS_LAST_ADMIN_FORBIDDEN"
    assert only_admin.groups.filter(name="admin").exists()


def test_non_superuser_cannot_grant_admin(client, customer):
    ensure_roles("admin")
    operator_admin = make_role_user(
        username="console_role_manager",
        role="operator",
        permission_codes=(
            "accounts.view_user",
            "accounts.change_user_role",
        ),
    )
    client.force_authenticate(user=operator_admin)

    response = client.put(
        f"/api/v1/admin/users/{customer.public_id}/roles/",
        {"roles": ["admin"]},
        format="json",
    )

    assert response.status_code == 403
    assert response.data["code"] == "ACCOUNTS_SUPERUSER_REQUIRED"


# ---------------------------------------------------------------------------
# V5-6 角色权限编辑
# ---------------------------------------------------------------------------
def test_role_catalog_and_permission_update(client, admin_user):
    ensure_roles("admin", "operator", "support")
    client.force_authenticate(user=admin_user)

    catalog = client.get("/api/v1/admin/roles/")
    assert catalog.status_code == 200
    role_names = [role["name"] for role in catalog.data["roles"]]
    assert role_names == ["admin", "operator", "support"]
    assert any(
        item["code"] == "accounts.change_user_role"
        for group in catalog.data["permission_groups"]
        for item in group["permissions"]
    )

    permissions = ["catalog.view_product", "orders.view_all_order"]
    response = client.put(
        "/api/v1/admin/roles/operator/permissions/",
        {"permissions": permissions},
        format="json",
    )
    assert response.status_code == 200
    operator_role = next(role for role in response.data["roles"] if role["name"] == "operator")
    assert operator_role["permissions"] == permissions
    assert set(
        Group.objects.get(name="operator").permissions.values_list(
            "content_type__app_label", "codename"
        )
    ) == {("catalog", "view_product"), ("orders", "view_all_order")}

    log = AuditLog.objects.filter(action="accounts.role.permissions").first()
    assert log is not None
    assert log.target_public_id == "operator"
    assert log.changes["after"]["permissions"] == permissions


def test_role_permission_update_rejects_unknown_and_customer_role(client, admin_user):
    client.force_authenticate(user=admin_user)

    assert (
        client.put(
            "/api/v1/admin/roles/operator/permissions/",
            {"permissions": ["catalog.not_exist"]},
            format="json",
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/v1/admin/roles/customer/permissions/",
            {"permissions": []},
            format="json",
        ).status_code
        == 404
    )


def test_only_superuser_can_edit_admin_role(client):
    group_admin = make_role_user(
        username="console_admin_editor",
        role="admin",
        permission_codes=("accounts.change_user_role",),
    )
    client.force_authenticate(user=group_admin)

    response = client.put(
        "/api/v1/admin/roles/admin/permissions/",
        {"permissions": ["accounts.change_user_role"]},
        format="json",
    )

    assert response.status_code == 403
    assert response.data["code"] == "ACCOUNTS_SUPERUSER_REQUIRED"


def test_support_and_operator_cannot_view_roles(client, support, operator):
    for user in (support, operator):
        client.force_authenticate(user=user)
        assert client.get("/api/v1/admin/roles/").status_code == 403
