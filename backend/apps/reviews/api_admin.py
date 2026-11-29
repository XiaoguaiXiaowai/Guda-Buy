"""评价管理端 HTTP 适配层（T1.1 / T1.2）。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.reviews import selectors, services
from apps.reviews.models import Review
from apps.reviews.serializers_admin import (
    AdminReviewSerializer,
    ReviewRejectSerializer,
)

ADMIN_REVIEW_PARAMS = [
    OpenApiParameter("status", str, description="状态：PENDING/APPROVED/REJECTED"),
    OpenApiParameter("rating", int, description="星级：1–5"),
    OpenApiParameter("keyword", str, description="订单号、商品名或评价内容关键词"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


class AdminReviewListView(generics.GenericAPIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("reviews.view_review",)}
    serializer_class = AdminReviewSerializer
    queryset = Review.objects.none()

    @extend_schema(
        summary="后台评价审核列表",
        description="运营按状态、星级与关键词筛选评价，含订单号、商品、用户与图片。",
        parameters=ADMIN_REVIEW_PARAMS,
        responses={200: AdminReviewSerializer(many=True)},
    )
    def get(self, request):
        queryset = selectors.admin_review_queryset(request.query_params)
        page = self.paginate_queryset(queryset)
        data = [selectors.admin_review_payload(review) for review in page]
        return self.get_paginated_response(data)


class AdminReviewApproveView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("reviews.approve_review",)}

    @extend_schema(
        summary="审核通过评价",
        description="仅待审核评价可通过；通过后前台展示并刷新商品评分聚合。",
        request=None,
        responses={200: AdminReviewSerializer},
    )
    def post(self, request, public_id: str):
        review = services.approve_review(request.user, public_id, actor=Actor.from_request(request))
        return Response(selectors.admin_review_payload(review))


class AdminReviewRejectView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("reviews.approve_review",)}

    @extend_schema(
        summary="审核驳回评价",
        description="仅待审核评价可驳回，必须填写原因；驳回后用户可覆盖重提。",
        request=ReviewRejectSerializer,
        responses={200: AdminReviewSerializer},
    )
    def post(self, request, public_id: str):
        serializer = ReviewRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = services.reject_review(
            request.user,
            public_id,
            serializer.validated_data["reject_reason"],
            actor=Actor.from_request(request),
        )
        return Response(selectors.admin_review_payload(review))
