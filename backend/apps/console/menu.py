"""管理端菜单元数据（架构文档 6.4 / T0.4）。

菜单由后端唯一定义：每项声明 `permission`，无权限节点剔除，空分组不返回。
菜单只收录已交付页面；用户与角色（C5）在对应迭代追加。
"""

from collections.abc import Iterable
from typing import Any

MENU_TREE: list[dict[str, Any]] = [
    {
        "key": "dashboard",
        "title": "仪表盘",
        "path": "/admin/dashboard",
        "icon": "Odometer",
        "permission": "console.view_dashboard",
        "children": [],
    },
    {
        "key": "orders",
        "title": "订单管理",
        "path": "/admin/orders",
        "icon": "List",
        "permission": "orders.view_all_order",
        "children": [],
    },
    {
        "key": "payments",
        "title": "支付流水",
        "path": "/admin/payments",
        "icon": "Wallet",
        "permission": "payments.view_payment",
        "children": [],
    },
    {
        "key": "catalog",
        "title": "商品",
        "path": "/admin/products",
        "icon": "Goods",
        "permission": None,
        "children": [
            {
                "key": "products",
                "title": "商品管理",
                "path": "/admin/products",
                "icon": "Goods",
                "permission": "catalog.view_product",
                "children": [],
            },
            {
                "key": "categories",
                "title": "分类管理",
                "path": "/admin/categories",
                "icon": "CollectionTag",
                "permission": "catalog.view_category",
                "children": [],
            },
        ],
    },
    {
        "key": "cms",
        "title": "内容运营",
        "path": "/admin/cms",
        "icon": "Document",
        "permission": "cms.view_page",
        "children": [],
    },
    {
        "key": "coupons",
        "title": "优惠券",
        "path": "/admin/coupons",
        "icon": "Ticket",
        "permission": "coupons.view_coupon",
        "children": [],
    },
    {
        "key": "reviews",
        "title": "评价审核",
        "path": "/admin/reviews",
        "icon": "ChatDotSquare",
        "permission": "reviews.view_review",
        "children": [],
    },
    {
        "key": "support",
        "title": "客服工作台",
        "path": "/admin/support",
        "icon": "Service",
        "permission": "support.view_conversation",
        "children": [],
    },
    {
        "key": "audit-logs",
        "title": "审计日志",
        "path": "/admin/audit-logs",
        "icon": "Tickets",
        "permission": "console.view_auditlog",
        "children": [],
    },
    {
        "key": "users",
        "title": "用户管理",
        "path": "/admin/users",
        "icon": "User",
        "permission": "accounts.view_user",
        "children": [],
    },
    {
        "key": "roles",
        "title": "角色权限",
        "path": "/admin/roles",
        "icon": "Key",
        "permission": "accounts.change_user_role",
        "children": [],
    },
]


def _filter_nodes(nodes: Iterable[dict[str, Any]], user) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    for node in nodes:
        children = _filter_nodes(node.get("children") or [], user)
        # 配置了子节点的分组：子节点全部不可见时整组不返回
        if node.get("children") and not children:
            continue
        permission = node.get("permission")
        if permission and not user.has_perm(permission):
            continue
        filtered.append({**node, "children": children})
    return filtered


def build_menu(user) -> list[dict[str, Any]]:
    """按权限过滤菜单树；超管由 `has_perm` 直接放行。"""
    return _filter_nodes(MENU_TREE, user)
