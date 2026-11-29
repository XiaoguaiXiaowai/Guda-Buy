"""订单管理端 HTTP 适配层（T1.1 / T1.2 / C4）。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.orders import selectors, services
from apps.orders.models import Order
from apps.orders.serializers_admin import (
    AdminOrderBriefSerializer,
    AdminOrderDetailSerializer,
    BatchOrderActionSerializer,
    BatchOrderResultSerializer,
    RefundOrderSerializer,
    ShipOrderSerializer,
)

ORDER_LIST_PARAMS = [
    OpenApiParameter("status", str, description="订单状态筛选"),
    OpenApiParameter("order_no", str, description="订单号模糊搜索"),
    OpenApiParameter("email", str, description="下单用户邮箱模糊搜索"),
    OpenApiParameter("created_from", str, description="创建日期起（YYYY-MM-DD）"),
    OpenApiParameter("created_to", str, description="创建日期止（YYYY-MM-DD）"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


def _fetch_order(order_no: str) -> Order:
    queryset = Order.objects.select_related("user", "user_coupon__coupon").prefetch_related(
        "items__sku", "payments", "status_logs"
    )
    order = queryset.filter(order_no=order_no, is_deleted=False).first()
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
        description="客服、运营、管理员可查看全量订单，支持状态、订单号、邮箱与创建日期筛选。",
        parameters=ORDER_LIST_PARAMS,
        responses={200: AdminOrderBriefSerializer(many=True)},
    )
    def get(self, request):
        queryset = selectors.order_queryset(params=request.query_params).select_related("user")
        page = self.paginate_queryset(queryset)
        data = [selectors.order_brief(order, include_user=True) for order in page]
        return self.get_paginated_response(data)


class AdminOrderDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("orders.view_all_order",)}

    @extend_schema(
        summary="后台订单详情",
        description="返回摘要、商品明细、收货信息、支付单与状态流水；收货信息按角色脱敏。",
        responses={200: AdminOrderDetailSerializer},
    )
    def get(self, request, order_no: str):
        order = _fetch_order(order_no)
        return Response(selectors.admin_order_detail(order, request.user))


class AdminOrderShipView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("orders.ship_order",)}

    @extend_schema(
        summary="订单发货",
        description="仅已支付订单可发货；填写运单号后状态转已发货并写入状态流水。",
        request=ShipOrderSerializer,
        responses={200: AdminOrderDetailSerializer},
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
        return Response(selectors.admin_order_detail(order, request.user))


class AdminOrderRefundView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("orders.refund_order",)}

    @extend_schema(
        summary="订单退款",
        description="仅已支付、已发货或已完成订单可退款；原因必填并写入审计与状态流水。",
        request=RefundOrderSerializer,
        responses={200: AdminOrderDetailSerializer},
    )
    def post(self, request, order_no: str):
        serializer = RefundOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.refund_order(
            order_no,
            serializer.validated_data["reason"],
            request.user,
            actor=Actor.from_request(request),
        )
        order = _fetch_order(order_no)
        return Response(selectors.admin_order_detail(order, request.user))


class AdminOrderBatchView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("orders.ship_order",)}

    @extend_schema(
        summary="订单批量操作",
        description="当前支持批量发货；单次最多 100 条，每条独立事务，允许部分成功。",
        request=BatchOrderActionSerializer,
        responses={200: BatchOrderResultSerializer},
    )
    def post(self, request):
        serializer = BatchOrderActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        params = ShipOrderSerializer(data=serializer.validated_data.get("params") or {})
        params.is_valid(raise_exception=True)
        result = services.batch_ship_orders(
            serializer.validated_data["ids"],
            params.validated_data["tracking_no"],
            request.user,
            actor=Actor.from_request(request),
        )
        return Response(result)
