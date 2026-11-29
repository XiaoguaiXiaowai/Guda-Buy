"""商品管理端 HTTP 适配层（T1.1 / T1.2）。

仅做认证、权限、入参校验与响应组装；路径与响应结构保持与迁移前一致。
"""

from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog import selectors, services
from apps.catalog.models import Product
from apps.catalog.serializers_admin import (
    AdminCategorySerializer,
    AdminProductSerializer,
    AdminSkuSerializer,
    CategoryWriteSerializer,
    ProductImageSerializer,
    ProductImageUploadSerializer,
    ProductWriteSerializer,
    SkuWriteSerializer,
    StockAdjustSerializer,
)
from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser

ADMIN_PRODUCT_PARAMS = [
    OpenApiParameter("category", str, description="分类 public_id"),
    OpenApiParameter("price_min", str, description="最低价下限"),
    OpenApiParameter("price_max", str, description="最高价上限"),
    OpenApiParameter("search", str, description="商品名称关键词"),
    OpenApiParameter("status", str, description="DRAFT / ON_SALE / OFF_SALE"),
    OpenApiParameter("stock", str, description="库存筛选：low 表示存在低库存 SKU"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


class AdminCategoryListCreateView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("catalog.view_category",), "POST": ("catalog.add_category",)}

    @extend_schema(summary="后台分类列表", responses=AdminCategorySerializer(many=True))
    def get(self, request):  # noqa: ARG002
        return Response(AdminCategorySerializer(selectors.admin_category_list(), many=True).data)

    @extend_schema(
        summary="新建分类",
        request=CategoryWriteSerializer,
        responses={201: AdminCategorySerializer},
    )
    def post(self, request):
        serializer = CategoryWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = services.create_category(**serializer.validated_data)
        category.product_count = 0
        return Response(AdminCategorySerializer(category).data, status=status.HTTP_201_CREATED)


class AdminCategoryDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {
        "PUT": ("catalog.change_category",),
        "DELETE": ("catalog.delete_category",),
    }

    @extend_schema(
        summary="更新分类",
        request=CategoryWriteSerializer,
        responses=AdminCategorySerializer,
    )
    def put(self, request, public_id: str):
        serializer = CategoryWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("parent_public_id", None)
        category = services.update_category(public_id, data)
        category.product_count = category.products.filter(is_deleted=False).count()
        return Response(AdminCategorySerializer(category).data)

    @extend_schema(summary="删除分类", responses={204: OpenApiResponse(description="已删除")})
    def delete(self, request, public_id: str):  # noqa: ARG002
        services.delete_category(public_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminProductListCreateView(generics.GenericAPIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("catalog.view_product",), "POST": ("catalog.add_product",)}
    serializer_class = AdminProductSerializer
    queryset = Product.objects.none()

    @extend_schema(
        summary="后台商品列表",
        parameters=ADMIN_PRODUCT_PARAMS,
        responses=AdminProductSerializer(many=True),
    )
    def get(self, request):
        queryset = selectors.admin_product_queryset(request.query_params).prefetch_related("images")
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @extend_schema(
        summary="新建商品",
        description="新建商品为草稿状态，至少创建一个在售 SKU 后才能上架。",
        request=ProductWriteSerializer,
        responses={201: AdminProductSerializer},
    )
    def post(self, request):
        serializer = ProductWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = services.create_product(
            serializer.validated_data,
            operator=request.user,
            actor=Actor.from_request(request),
        )
        return Response(
            AdminProductSerializer(product, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class AdminProductDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {
        "GET": ("catalog.view_product",),
        "PUT": ("catalog.change_product",),
        "DELETE": ("catalog.delete_product",),
    }

    @extend_schema(summary="后台商品详情", responses=AdminProductSerializer)
    def get(self, request, public_id: str):
        product = selectors.get_admin_product(public_id)
        return Response(AdminProductSerializer(product, context={"request": request}).data)

    @extend_schema(
        summary="更新商品", request=ProductWriteSerializer, responses=AdminProductSerializer
    )
    def put(self, request, public_id: str):
        serializer = ProductWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        product = services.update_product(
            public_id,
            serializer.validated_data,
            operator=request.user,
            actor=Actor.from_request(request),
        )
        product = selectors.get_admin_product(product.public_id)
        return Response(AdminProductSerializer(product, context={"request": request}).data)

    @extend_schema(
        summary="下架并软删除商品",
        responses={204: OpenApiResponse(description="已删除")},
    )
    def delete(self, request, public_id: str):
        services.delete_product(public_id, operator=request.user, actor=Actor.from_request(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminProductPublishView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("catalog.change_product",)}

    @extend_schema(summary="上架商品", request=None, responses=AdminProductSerializer)
    def post(self, request, public_id: str):
        services.publish_product(
            public_id, operator=request.user, actor=Actor.from_request(request)
        )
        product = selectors.get_admin_product(public_id)
        return Response(AdminProductSerializer(product, context={"request": request}).data)


class AdminProductUnpublishView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("catalog.change_product",)}

    @extend_schema(summary="下架商品", request=None, responses=AdminProductSerializer)
    def post(self, request, public_id: str):
        services.unpublish_product(
            public_id, operator=request.user, actor=Actor.from_request(request)
        )
        product = selectors.get_admin_product(public_id)
        return Response(AdminProductSerializer(product, context={"request": request}).data)


class AdminSkuListCreateView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("catalog.view_product",), "POST": ("catalog.change_product",)}

    @extend_schema(summary="SKU 列表", responses=AdminSkuSerializer(many=True))
    def get(self, request, public_id: str):  # noqa: ARG002
        product = services.get_product(public_id)
        skus = product.skus.filter(is_deleted=False).order_by("id")
        return Response(AdminSkuSerializer(skus, many=True).data)

    @extend_schema(
        summary="新建 SKU", request=SkuWriteSerializer, responses={201: AdminSkuSerializer}
    )
    def post(self, request, public_id: str):
        product = services.get_product(public_id)
        serializer = SkuWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sku = services.create_sku(product, serializer.validated_data)
        return Response(AdminSkuSerializer(sku).data, status=status.HTTP_201_CREATED)


class AdminSkuDetailView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PUT": ("catalog.change_product",)}

    @extend_schema(summary="更新 SKU", request=SkuWriteSerializer, responses=AdminSkuSerializer)
    def put(self, request, public_id: str):
        serializer = SkuWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        sku = services.update_sku(public_id, serializer.validated_data)
        return Response(AdminSkuSerializer(sku).data)


class AdminSkuStockView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"PATCH": ("catalog.change_stock",)}

    @extend_schema(
        summary="调整库存",
        description="仅支持正整数增量，调整后不得超过库存上限，每次调整写入库存流水。",
        request=StockAdjustSerializer,
        responses=AdminSkuSerializer,
    )
    def patch(self, request, public_id: str):
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sku = services.adjust_stock(
            public_id,
            serializer.validated_data["change"],
            reason=serializer.validated_data.get("reason", ""),
            operator=request.user,
            actor=Actor.from_request(request),
        )
        return Response(AdminSkuSerializer(sku).data)


class AdminProductImageUploadView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("catalog.change_product",)}

    @extend_schema(
        summary="上传商品图",
        description="白名单 jpg/jpeg/png/webp，最大 5MB，尺寸不超过 4096px；首图自动设为主图。",
        request=ProductImageUploadSerializer,
        responses={201: ProductImageSerializer},
    )
    def post(self, request, public_id: str):
        serializer = ProductImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        image = services.save_product_image(public_id, serializer.validated_data["file"])
        return Response(ProductImageSerializer(image).data, status=status.HTTP_201_CREATED)


class AdminProductImageDeleteView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"DELETE": ("catalog.change_product",)}

    @extend_schema(summary="删除商品图", responses={204: OpenApiResponse(description="已删除")})
    def delete(self, request, public_id: str, image_public_id: str):  # noqa: ARG002
        services.delete_product_image(public_id, image_public_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
