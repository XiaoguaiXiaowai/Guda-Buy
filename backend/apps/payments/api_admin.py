"""支付管理端 HTTP 适配层（T1.1 / T1.2）。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.payments import selectors
from apps.payments.models import Payment
from apps.payments.serializers_admin import AdminPaymentSerializer

PAYMENT_LIST_PARAMS = [
    OpenApiParameter("order_no", str, description="订单号模糊搜索"),
    OpenApiParameter("payment_no", str, description="支付单号模糊搜索"),
    OpenApiParameter("status", str, description="支付状态：PENDING/SUCCESS/FAILED/CLOSED"),
    OpenApiParameter("channel", str, description="支付渠道"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


class AdminPaymentListView(generics.GenericAPIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("payments.view_payment",)}
    serializer_class = AdminPaymentSerializer
    queryset = Payment.objects.none()

    @extend_schema(
        summary="后台支付流水",
        description="运营/管理员查询支付流水，支持订单号、支付单号、状态与渠道筛选。",
        parameters=PAYMENT_LIST_PARAMS,
        responses={200: AdminPaymentSerializer(many=True)},
    )
    def get(self, request):
        queryset = selectors.admin_payment_queryset(request.query_params)
        page = self.paginate_queryset(queryset)
        data = [selectors.admin_payment_brief(payment) for payment in page]
        return self.get_paginated_response(data)


class AdminPaymentDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("payments.view_payment",)}

    @extend_schema(
        summary="后台支付详情",
        description="返回支付单号、订单号、渠道、金额、状态与时间；不返回签名等敏感凭证。",
        responses={200: AdminPaymentSerializer},
    )
    def get(self, request, payment_no: str):  # noqa: ARG002
        payment = selectors.get_admin_payment(payment_no)
        if payment is None:
            raise BusinessError("PAYMENT_NOT_FOUND", "支付单不存在", http_status=404)
        return Response(selectors.admin_payment_brief(payment))
