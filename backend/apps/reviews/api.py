"""评价 HTTP 适配层：商城端评价列表、订单评价与图片上传；管理端见 `api_admin.py`。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.common.exceptions import BusinessError
from apps.reviews import selectors, services
from apps.reviews.models import Review
from apps.reviews.serializers import (
    PublicReviewSerializer,
    ReviewEligibilitySerializer,
    ReviewImageSerializer,
    ReviewImageUploadSerializer,
    ReviewSubmitSerializer,
)


# ---------------------------------------------------------------------------
# 前台
# ---------------------------------------------------------------------------
class ProductReviewListView(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = PublicReviewSerializer
    queryset = Review.objects.none()

    @extend_schema(
        summary="商品评价列表",
        description="仅返回审核通过的评价，按时间倒序分页；匿名评价昵称脱敏且不含用户名。",
        parameters=[
            OpenApiParameter("page", int, description="页码，从 1 开始"),
            OpenApiParameter("page_size", int, description="每页条数，最大 100"),
        ],
        responses={200: PublicReviewSerializer(many=True)},
    )
    def get(self, request, public_id: str):  # noqa: ARG002
        if not Product.objects.filter(public_id=public_id, is_deleted=False).exists():
            raise BusinessError("PRODUCT_NOT_FOUND", "商品不存在", http_status=404)
        queryset = selectors.public_review_queryset(public_id)
        page = self.paginate_queryset(queryset)
        data = [selectors.public_review_payload(review) for review in page]
        return self.get_paginated_response(data)


class OrderReviewView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="查询订单可评状态",
        description="仅订单本人可访问；返回是否可评、不可评原因、评价窗口截止时间与已有评价。",
        responses={200: ReviewEligibilitySerializer},
    )
    def get(self, request, order_no: str):
        order, review = services.get_order_review_state(request.user, order_no)
        return Response(selectors.eligibility_payload(order, review))

    @extend_schema(
        summary="提交订单评价",
        description="仅已完成且 7 天内订单可评；一单一评，驳回后可覆盖重提并回到待审核。",
        request=ReviewSubmitSerializer,
        responses={201: ReviewEligibilitySerializer, 200: ReviewEligibilitySerializer},
    )
    def post(self, request, order_no: str):
        serializer = ReviewSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review, created = services.submit_review(request.user, order_no, serializer.validated_data)
        order, review = services.get_order_review_state(request.user, order_no)
        payload = selectors.eligibility_payload(order, review)
        return Response(
            payload,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class ReviewImageUploadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="上传评价图片",
        description="仅评价本人；白名单 jpg/jpeg/png/webp，单张不超过 5MB，最多 3 张。",
        request=ReviewImageUploadSerializer,
        responses={201: ReviewImageSerializer},
    )
    def post(self, request, public_id: str):
        serializer = ReviewImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        image = services.add_review_image(
            request.user, public_id, serializer.validated_data["file"]
        )
        return Response(selectors.review_image_payload(image), status=status.HTTP_201_CREATED)
