"""管理控制台统一权限类（架构文档 6.2 / T0.2）。

- `IsConsoleUser`：已认证、`is_active`，且属于管理端角色或拥有任一管理端权限。
- `HasConsolePermission`：按视图声明的 `required_perms` 与 HTTP 方法校验权限点。

约定：`required_perms` 只接受元组、字符串或按方法映射的字典；空声明直接拒绝，
避免新增接口漏写权限点后变成“登录即可访问”。
"""

from collections.abc import Iterable

from rest_framework.permissions import BasePermission

from apps.common.exceptions import BusinessError

CONSOLE_ROLES = ("admin", "operator", "support")

# 管理端权限点所属 app_label；用于识别“未加入角色组但被单独授权”的账号
CONSOLE_PERMISSION_DOMAINS = frozenset(
    {
        "console",
        "accounts",
        "catalog",
        "cms",
        "coupons",
        "orders",
        "payments",
        "reviews",
        "support",
    }
)

FORBIDDEN_CODE = "CONSOLE_FORBIDDEN"
FORBIDDEN_MESSAGE = "无管理端访问权限"


def is_console_user(user) -> bool:
    """管理端身份判定：超管、管理端角色，或持有任一管理端权限点。"""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not user.is_active:
        return False
    if user.is_superuser:
        return True
    if user.groups.filter(name__in=CONSOLE_ROLES).exists():
        return True
    return any(
        permission.split(".", 1)[0] in CONSOLE_PERMISSION_DOMAINS
        for permission in user.get_all_permissions()
    )


def _resolve_required_perms(view, method: str) -> tuple[str, ...]:
    declared = getattr(view, "required_perms", None)
    if not declared:
        return ()
    if isinstance(declared, dict):
        method = method.upper()
        # HEAD 与 GET 同权；OPTIONS 仅暴露允许方法，不参与业务权限判定
        if method == "HEAD":
            method = "GET"
        declared = declared.get(method, ())
    if isinstance(declared, str):
        return (declared,)
    if isinstance(declared, Iterable):
        return tuple(declared)
    return ()


class IsConsoleUser(BasePermission):
    """认证 + 管理端身份。未登录交给 DRF 返回 401，已登录但无身份返回 403。"""

    message = FORBIDDEN_MESSAGE

    def has_permission(self, request, view) -> bool:  # noqa: ARG002
        user = request.user
        if user is None or not getattr(user, "is_authenticated", False):
            return False
        if not is_console_user(user):
            raise BusinessError(FORBIDDEN_CODE, FORBIDDEN_MESSAGE, http_status=403)
        return True


class HasConsolePermission(BasePermission):
    """按视图声明的权限点校验；空声明或权限不足统一返回 CONSOLE_FORBIDDEN。"""

    message = "无权限执行该操作"

    def has_permission(self, request, view) -> bool:
        user = request.user
        if user is None or not getattr(user, "is_authenticated", False):
            return False
        if request.method == "OPTIONS":
            return True
        required = _resolve_required_perms(view, request.method)
        if not required:
            raise BusinessError(FORBIDDEN_CODE, "接口未声明权限点", http_status=403)
        if not user.is_active or not user.has_perms(required):
            raise BusinessError(FORBIDDEN_CODE, self.message, http_status=403)
        return True
