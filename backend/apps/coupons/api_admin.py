"""优惠券管理端 HTTP 适配层（T1.1 / T1.2）。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import BusinessError
from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.coupons import selectors, services
from apps.coupons.models import Coupon
from apps.coupons.serializers_admin import AdminCouponSerializer, CouponWriteSerializer

ADMIN_COUPON_PARAMS = [
    OpenApiParameter("status", str, description="状态：DRAFT/ACTIVE/STOPPED"),
    OpenApiParameter("coupon_type", str, description="类型：FIXED/DISCOUNT/FREE_SHIPPING"),
    OpenApiParameter("keyword", str, description="券名称关键词"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


class AdminCouponListCreateView(generics.GenericAPIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("coupons.view_coupon",), "POST": ("coupons.add_coupon",)}
    serializer_class = AdminCouponSerializer
    queryset = Coupon.objects.none()

    @extend_schema(
        summary="后台券列表",
        description="运营查看券模板，含领取量、使用量与适用范围；支持状态与类型筛选。",
        parameters=ADMIN_COUPON_PARAMS,
        responses={200: AdminCouponSerializer(many=True)},
    )
    def get(self, request):
        queryset = selectors.admin_coupon_queryset(request.query_params)
        page = self.paginate_queryset(queryset)
        data = [selectors.admin_coupon_payload(coupon) for coupon in page]
        return self.get_paginated_response(data)

    @extend_schema(
        summary="创建优惠券",
        description="运营创建券模板与适用范围；非法参数返回明确业务码。",
        request=CouponWriteSerializer,
        responses={201: AdminCouponSerializer},
    )
    def post(self, request):
        serializer = CouponWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        coupon = services.create_coupon(
            request.user, serializer.validated_data, actor=Actor.from_request(request)
        )
        coupon = selectors.admin_coupon_queryset({}).filter(public_id=coupon.public_id).first()
        return Response(selectors.admin_coupon_payload(coupon), status=status.HTTP_201_CREATED)


class AdminCouponDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PATCH": ("coupons.change_coupon",)}

    @extend_schema(
        summary="修改优惠券",
        description="仅未开始发放（领取量为 0）的券可修改；可调整范围、门槛、发行量与状态。",
        request=CouponWriteSerializer,
        responses={200: AdminCouponSerializer},
    )
    def patch(self, request, public_id: str):
        queryset = selectors.admin_coupon_queryset({})
        coupon = queryset.filter(public_id=public_id).first()
        if coupon is None:
            raise BusinessError("COUPON_NOT_FOUND", "优惠券不存在", http_status=404)
        serializer = CouponWriteSerializer(data=request.data, partial=True, instance=coupon)
        serializer.is_valid(raise_exception=True)
        services.update_coupon(
            request.user,
            public_id,
            serializer.validated_data,
            actor=Actor.from_request(request),
        )
        coupon = selectors.admin_coupon_queryset({}).filter(public_id=public_id).first()
        return Response(selectors.admin_coupon_payload(coupon))
