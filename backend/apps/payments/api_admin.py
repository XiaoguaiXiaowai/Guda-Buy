"""支付管理端 HTTP 适配层（T1.1 / T1.2）。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics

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
