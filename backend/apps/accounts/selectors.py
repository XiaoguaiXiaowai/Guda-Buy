"""账号只读查询：本人地址与管理端用户/角色视图（C5）。"""

from django.contrib.auth.models import Group, Permission
from django.db.models import Count, Q

from apps.accounts.models import Address, User
from apps.common.crypto import mask_email, mask_phone
from apps.console.permissions import CONSOLE_PERMISSION_DOMAINS, CONSOLE_ROLES

ROLE_LABELS = {
    "admin": "管理员",
    "operator": "运营",
    "support": "客服",
    "customer": "会员",
}

APP_LABELS = {
    "console": "控制台",
    "accounts": "用户与角色",
    "catalog": "商品",
    "cms": "内容运营",
    "coupons": "优惠券",
    "orders": "订单",
    "payments": "支付",
    "reviews": "评价",
    "support": "客服",
}

ROLE_ORDER = {"admin": 0, "operator": 1, "support": 2, "customer": 3}

USER_STATUS_FILTERS = {"active": True, "inactive": False}


def get_user_address(user, public_id: str):
    return Address.objects.filter(user=user, public_id=public_id).first()


# ---------------------------------------------------------------------------
# 管理端用户
# ---------------------------------------------------------------------------
def admin_user_queryset(*, search: str = "", status: str = "", role: str = ""):
    """管理端用户列表：排除软删除，支持昵称/邮箱/用户名搜索与状态、角色筛选。"""
    queryset = (
        User.objects.filter(is_deleted=False)
        .prefetch_related("groups")
        .order_by("-created_at", "-id")
    )
    keyword = (search or "").strip()
    if keyword:
        queryset = queryset.filter(
            Q(nickname__icontains=keyword)
            | Q(email__icontains=keyword)
            | Q(username__icontains=keyword)
        )
    if status in USER_STATUS_FILTERS:
        queryset = queryset.filter(is_active=USER_STATUS_FILTERS[status])
    role_name = (role or "").strip()
    if role_name:
        queryset = queryset.filter(groups__name=role_name).distinct()
    return queryset


def get_admin_user(public_id: str) -> User | None:
    return (
        User.objects.filter(public_id=public_id, is_deleted=False)
        .prefetch_related("groups")
        .first()
    )


def user_roles(user) -> list[str]:
    return sorted(user.groups.values_list("name", flat=True), key=_role_sort_key)


def _role_sort_key(name: str) -> tuple[int, str]:
    return (ROLE_ORDER.get(name, 99), name)


def admin_user_payload(user) -> dict:
    """列表/详情共用：手机号与邮箱脱敏，绝不返回密码哈希。"""
    return {
        "public_id": user.public_id,
        "username": user.username,
        "nickname": user.nickname,
        "email": mask_email(user.email),
        "phone": mask_phone(user.phone),
        "roles": user_roles(user),
        "is_active": user.is_active,
        "last_login_at": user.last_login_at,
        "created_at": user.created_at,
    }


def admin_user_detail(user) -> dict:
    payload = admin_user_payload(user)
    payload.update(
        {
            "gender_label": user.get_gender_display(),
            "is_superuser": user.is_superuser,
        }
    )
    return payload


# ---------------------------------------------------------------------------
# 管理端角色与权限点
# ---------------------------------------------------------------------------
def _console_roles():
    groups = (
        Group.objects.filter(name__in=CONSOLE_ROLES)
        .prefetch_related("permissions__content_type")
        .annotate(member_count=Count("user", distinct=True))
    )
    return sorted(groups, key=lambda group: _role_sort_key(group.name))


def role_permission_codes(group) -> list[str]:
    return sorted(
        f"{permission.content_type.app_label}.{permission.codename}"
        for permission in group.permissions.all()
    )


def permission_groups() -> list[dict]:
    """按 app_label 分组的可分配权限点；仅暴露管理端业务域。"""
    permissions = (
        Permission.objects.filter(content_type__app_label__in=CONSOLE_PERMISSION_DOMAINS)
        .select_related("content_type")
        .order_by("content_type__app_label", "codename")
    )
    grouped: dict[str, list[dict]] = {}
    for permission in permissions:
        app_label = permission.content_type.app_label
        grouped.setdefault(app_label, []).append(
            {
                "code": f"{app_label}.{permission.codename}",
                "name": permission.name,
            }
        )
    app_order = {app_label: index for index, app_label in enumerate(APP_LABELS)}
    return [
        {
            "app_label": app_label,
            "label": APP_LABELS.get(app_label, app_label),
            "permissions": items,
        }
        for app_label, items in sorted(
            grouped.items(), key=lambda item: (app_order.get(item[0], 99), item[0])
        )
    ]


def role_catalog(user) -> dict:
    """角色与权限点清单；`admin` 角色仅超管可编辑。"""
    return {
        "roles": [
            {
                "name": group.name,
                "label": ROLE_LABELS.get(group.name, group.name),
                "member_count": group.member_count,
                "permissions": role_permission_codes(group),
                "editable": group.name != "admin" or user.is_superuser,
            }
            for group in _console_roles()
        ],
        "permission_groups": permission_groups(),
    }


def active_admin_count(*, exclude_pk=None) -> int:
    """当前有效（未删除、启用）的 admin 组成员数量，用于“最后一个管理员”保护。"""
    queryset = User.objects.filter(
        is_deleted=False,
        is_active=True,
        groups__name="admin",
    )
    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)
    return queryset.distinct().count()
