"""管理控制台 HTTP 适配层：权限快照（T0.4）。"""

from django.contrib.auth.models import Permission
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.console.menu import build_menu
from apps.console.permissions import IsConsoleUser
from apps.console.serializers import AdminSnapshotSerializer


def _all_permission_codes() -> list[str]:
    rows = Permission.objects.values_list("content_type__app_label", "codename")
    return sorted(f"{app_label}.{codename}" for app_label, codename in rows)


def _permission_codes(user) -> list[str]:
    if user.is_superuser:
        return _all_permission_codes()
    return sorted(user.get_all_permissions())


class ConsoleMeView(APIView):
    """GET /api/v1/admin/me/：管理端唯一能力发现入口。"""

    permission_classes = [IsConsoleUser]

    @extend_schema(
        summary="管理端权限快照",
        description="返回当前操作者资料、权限点集合与按权限过滤后的菜单树。",
        responses={
            200: AdminSnapshotSerializer,
            401: OpenApiResponse(description="未登录或令牌失效"),
            403: OpenApiResponse(description="非管理端身份或无任何菜单权限"),
        },
    )
    def get(self, request):
        user = request.user
        menus = build_menu(user)
        if not menus:
            raise BusinessError("CONSOLE_MENU_EMPTY", "账号没有任何管理端菜单权限", http_status=403)

        return Response(
            {
                "user": {
                    "public_id": user.public_id,
                    "nickname": user.nickname,
                    "email": user.email,
                    "roles": sorted(user.groups.values_list("name", flat=True)),
                },
                "permissions": _permission_codes(user),
                "menus": menus,
            }
        )
