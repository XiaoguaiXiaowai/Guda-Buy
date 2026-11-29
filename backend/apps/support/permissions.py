"""客服权限辅助：仅保留服务层所需的客服身份判定，DRF 权限统一由 console 提供。"""


def is_support_staff(user) -> bool:
    """客服坐席判定：持有客服会话查看权限（超管天然满足）。"""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not user.is_active:
        return False
    return user.has_perm("support.view_conversation")
