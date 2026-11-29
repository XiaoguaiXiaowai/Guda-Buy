"""商品 HTTP 适配层：仅商城端浏览接口，管理端见 `api_admin.py`。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog import selectors
from apps.catalog.models import Product
from apps.catalog.serializers import (
    CategoryTreeItemSerializer,
    ProductDetailSerializer,
    ProductListItemSerializer,
    ProductSuggestSerializer,
)
from apps.common.exceptions import BusinessError

PUBLIC_PRODUCT_PARAMS = [
    OpenApiParameter("category", str, description="分类 public_id；一级分类自动包含二级"),
    OpenApiParameter("price_min", str, description="最低价下限"),
    OpenApiParameter("price_max", str, description="最高价上限"),
    OpenApiParameter("search", str, description="商品名称关键词（最多 30 字）"),
    OpenApiParameter("ordering", str, description="price / -price / sales / -sales / created_at"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


# ---------------------------------------------------------------------------
# 前台
# ---------------------------------------------------------------------------
class CategoryTreeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="分类树",
        description="返回两级分类树与各分类在售商品数，结果按版本号缓存 1 小时。",
        responses={200: CategoryTreeItemSerializer(many=True)},
    )
    def get(self, request):  # noqa: ARG002
        return Response(selectors.category_tree())


class ProductListView(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = ProductListItemSerializer
    queryset = Product.objects.none()

    @extend_schema(
        summary="商品列表",
        description="仅返回在售商品；支持分类、价格区间、关键词与白名单排序。",
        parameters=PUBLIC_PRODUCT_PARAMS,
        responses={200: ProductListItemSerializer(many=True)},
    )
    def get(self, request):
        queryset = selectors.list_products(request.query_params)
        page = self.paginate_queryset(queryset)
        items = [selectors.product_list_item(product) for product in page]
        return self.get_paginated_response(items)


class ProductDetailView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="商品详情",
        description="返回在售 SKU、图集与库存状态；下架或不存在均返回 404 PRODUCT_NOT_FOUND。",
        responses={200: ProductDetailSerializer},
    )
    def get(self, request, public_id: str):  # noqa: ARG002
        payload = selectors.get_product_detail(public_id)
        if payload is None:
            raise BusinessError("PRODUCT_NOT_FOUND", "商品不存在或已下架", http_status=404)
        return Response(payload)


class RelatedProductsView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="相关推荐",
        description="同分类在售热销商品，最多 8 条。",
        responses={200: ProductListItemSerializer(many=True)},
    )
    def get(self, request, public_id: str):  # noqa: ARG002
        return Response(selectors.list_related(public_id))


class ProductSuggestView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        summary="搜索联想",
        description="按商品名前缀优先匹配，最多 10 条。",
        parameters=[OpenApiParameter("keyword", str, required=True)],
        responses={200: ProductSuggestSerializer(many=True)},
    )
    def get(self, request):
        return Response(selectors.suggest(request.query_params.get("keyword") or ""))
