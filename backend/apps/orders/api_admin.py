"""订单管理端 HTTP 适配层（T1.1 / T1.2）。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.orders import selectors, services
from apps.orders.models import Order
from apps.orders.serializers import OrderDetailSerializer
from apps.orders.serializers_admin import AdminOrderBriefSerializer, ShipOrderSerializer

ORDER_LIST_PARAMS = [
    OpenApiParameter("status", str, description="订单状态筛选"),
    OpenApiParameter("order_no", str, description="订单号模糊搜索"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


def _fetch_order(order_no: str) -> Order:
    queryset = Order.objects.select_related("user", "user_coupon__coupon").prefetch_related(
        "items__sku", "payments", "status_logs"
    )
    order = queryset.filter(order_no=order_no).first()
    if order is None:
        raise BusinessError("ORDER_NOT_FOUND", "订单不存在", http_status=404)
    return order


class AdminOrderListView(generics.GenericAPIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("orders.view_all_order",)}
    serializer_class = AdminOrderBriefSerializer
    queryset = Order.objects.none()

    @extend_schema(
        summary="后台订单查询",
        description="客服、运营、管理员可查看全量订单，支持状态与订单号筛选。",
        parameters=ORDER_LIST_PARAMS,
        responses={200: AdminOrderBriefSerializer(many=True)},
    )
    def get(self, request):
        queryset = selectors.order_queryset(params=request.query_params).select_related("user")
        page = self.paginate_queryset(queryset)
        data = [selectors.order_brief(order, include_user=True) for order in page]
        return self.get_paginated_response(data)


class AdminOrderShipView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("orders.ship_order",)}

    @extend_schema(
        summary="订单发货",
        description="仅已支付订单可发货；填写运单号后状态转已发货并写入状态流水。",
        request=ShipOrderSerializer,
        responses={200: OrderDetailSerializer},
    )
    def post(self, request, order_no: str):
        serializer = ShipOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.ship_order(
            order_no,
            serializer.validated_data["tracking_no"],
            request.user,
            actor=Actor.from_request(request),
        )
        order = _fetch_order(order_no)
        return Response(selectors.order_detail(order, include_user=True))
