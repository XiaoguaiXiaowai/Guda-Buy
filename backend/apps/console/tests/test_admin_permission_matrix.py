"""C7 全量管理端权限矩阵（T7.3 / V7-1）。

与 C1 的抽样矩阵不同，这里直接遍历 URLconf 中全部 `/api/v1/admin/**` 路由，
按视图声明的方法与 `required_perms` 推导期望，覆盖匿名 / 会员 / 客服 / 运营 / 管理员
五类身份，保证新增接口不会出现“能看就能改”或漏声明权限点。
"""

import re

import pytest
from django.urls import URLPattern, URLResolver, get_resolver

from apps.accounts.management.commands.init_roles import ROLE_PERMISSIONS
from apps.console.permissions import _resolve_required_perms
from apps.console.tests.conftest import make_role_user

pytestmark = pytest.mark.django_db

ADMIN_PREFIX = "api/v1/admin/"
# 存在权限点即视为放行；对象不存在或入参缺失由业务层返回 4xx，不属于越权
ALLOWED_STATUS = {200, 201, 204, 400, 404, 409, 410, 422}
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
PLACEHOLDER = "no-such-id"


def _walk(resolver, prefix: str = ""):
    for entry in resolver.url_patterns:
        if isinstance(entry, URLResolver):
            yield from _walk(entry, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            yield prefix + str(entry.pattern), entry


def _collect_routes() -> list[tuple[str, type]]:
    """收集管理端接口路径与视图类；路径参数统一替换为不存在的占位值。"""
    routes: list[tuple[str, type]] = []
    for raw_path, entry in _walk(get_resolver()):
        if not raw_path.startswith(ADMIN_PREFIX):
            continue
        view_class = getattr(entry.callback, "cls", None)
        if view_class is None:
            continue
        path = "/" + re.sub(r"<[^>]+>", PLACEHOLDER, raw_path)
        routes.append((path, view_class))
    return sorted(routes)


ROUTES = _collect_routes()
ROUTE_CASES = [
    pytest.param(
        path,
        view_class,
        method,
        id=f"{method}-{path}-{view_class.__name__}",
    )
    for path, view_class in ROUTES
    for method in METHODS
    if hasattr(view_class, method.lower())
]


def _role_perms(role: str) -> set[str]:
    return set(ROLE_PERMISSIONS.get(role, ()))


@pytest.fixture
def role_users(db):
    users = {
        "support": make_role_user(
            username="matrix_support", role="support", permission_codes=ROLE_PERMISSIONS["support"]
        ),
        "operator": make_role_user(
            username="matrix_operator",
            role="operator",
            permission_codes=ROLE_PERMISSIONS["operator"],
        ),
        "customer": make_role_user(username="matrix_customer", role="customer"),
    }
    from apps.accounts.models import User

    users["admin"] = User.objects.create_superuser(
        username="matrix_admin", email="matrix_admin@example.com", password="Passw0rd123"
    )
    return users


def _call(client, method: str, path: str):
    if method == "GET":
        return client.get(path)
    if method == "DELETE":
        return client.delete(path)
    return getattr(client, method.lower())(path, {}, format="json")


def test_all_admin_routes_declare_required_perms():
    """除唯一的能力发现入口外，管理端接口每个方法都必须声明权限点。"""
    missing = []
    for path, view_class in ROUTES:
        if path == f"/{ADMIN_PREFIX}me/":
            continue
        for method in METHODS:
            if not hasattr(view_class, method.lower()):
                continue
            if not _resolve_required_perms(view_class, method):
                missing.append(f"{method} {path}")
    assert missing == [], "以下管理端接口未声明 required_perms：" + ", ".join(missing)


@pytest.mark.parametrize(("path", "view_class", "method"), ROUTE_CASES)
def test_admin_route_permission_matrix(client, role_users, path, view_class, method):
    required = _resolve_required_perms(view_class, method)

    # 匿名：统一 401，不暴露接口是否存在
    client.force_authenticate(user=None)
    assert _call(client, method, path).status_code == 401, f"匿名访问 {method} {path}"

    # 会员：统一 403
    client.force_authenticate(user=role_users["customer"])
    assert _call(client, method, path).status_code == 403, f"会员访问 {method} {path}"

    for role in ("support", "operator"):
        allowed = set(required) <= _role_perms(role)
        expected = ALLOWED_STATUS if allowed else {403}
        client.force_authenticate(user=role_users[role])
        status_code = _call(client, method, path).status_code
        assert status_code in expected, (
            f"{role} 访问 {method} {path} 返回 {status_code}，期望 {sorted(expected)}"
        )

    # 超管：声明了权限点即可通过，业务层可返回 4xx
    client.force_authenticate(user=role_users["admin"])
    assert _call(client, method, path).status_code in ALLOWED_STATUS


def test_write_endpoints_never_pass_for_read_only_roles(client, role_users):
    """反向断言：任何写接口都不能被只读角色（会员 / 无写权限点角色）放行。"""
    read_only_roles = ("customer", "support")
    violations = []
    for path, view_class, method in ROUTE_CASES:
        if method in ("GET", "HEAD", "OPTIONS"):
            continue
        required = set(_resolve_required_perms(view_class, method))
        for role in read_only_roles:
            if required <= _role_perms(role):
                continue
            client.force_authenticate(user=role_users[role])
            if _call(client, method, path).status_code != 403:
                violations.append(f"{role} {method} {path}")
    assert violations == [], "以下写接口对只读角色未返回 403：" + ", ".join(violations)
