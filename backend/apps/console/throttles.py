"""管理端写接口限流（架构文档 7.6 / 9.3 / T7.1）。

`AdminWriteThrottle` 挂在 DRF 全局默认限流链上，只对 `/api/v1/admin/**` 的
非安全方法生效；其他路径与只读请求直接放行，避免影响商城前台与查询性能。
速率取 `DEFAULT_THROTTLE_RATES["admin_write"]`（默认 120/min）。
"""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from rest_framework.throttling import SimpleRateThrottle

ADMIN_API_PREFIX = "/api/v1/admin/"
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def is_admin_write_request(request) -> bool:
    """是否为管理端写请求：路径前缀 + 非安全方法。"""
    path = getattr(request, "path", "") or ""
    method = (getattr(request, "method", "") or "").upper()
    return path.startswith(ADMIN_API_PREFIX) and method in WRITE_METHODS


class AdminWriteThrottle(SimpleRateThrottle):
    """按操作者维度限制管理端写接口频率；超限由全局异常处理返回 429。"""

    scope = "admin_write"

    def get_rate(self) -> str:
        """实时读取配置，避免 `SimpleRateThrottle.THROTTLE_RATES` 在导入时被绑定。"""
        try:
            return settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"][self.scope]
        except KeyError as exc:
            raise ImproperlyConfigured(f"缺少 DEFAULT_THROTTLE_RATES['{self.scope}'] 配置") from exc

    def allow_request(self, request, view) -> bool:  # noqa: ARG002
        if not is_admin_write_request(request):
            return True
        return super().allow_request(request, view)

    def get_cache_key(self, request, view) -> str | None:  # noqa: ARG002
        if not is_admin_write_request(request):
            return None

        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            ident = f"user:{user.pk}"
        else:
            ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}
