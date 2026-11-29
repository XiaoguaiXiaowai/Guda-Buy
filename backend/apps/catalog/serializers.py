"""商品中心商城端入参校验与出参序列化。

管理端 DTO 见 `serializers_admin.py`，避免与商城端混用。
"""

from rest_framework import serializers


# ---------------------------------------------------------------------------
# 前台输出
# ---------------------------------------------------------------------------
class CategoryTreeItemSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    name = serializers.CharField()
    sort_weight = serializers.IntegerField()
    product_count = serializers.IntegerField()
    children = serializers.ListField(child=serializers.DictField(), default=list)


class ProductListItemSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    name = serializers.CharField()
    subtitle = serializers.CharField()
    main_image = serializers.CharField()
    price_min = serializers.CharField()
    price_max = serializers.CharField()
    sales_count = serializers.IntegerField()
    category = serializers.DictField()


class SkuPublicSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    sku_code = serializers.CharField()
    spec_text = serializers.CharField()
    specs = serializers.DictField()
    sale_price = serializers.CharField()
    original_price = serializers.CharField(allow_null=True)
    stock = serializers.IntegerField()
    stock_status = serializers.CharField()
    stock_text = serializers.CharField()
    status = serializers.CharField()


class ProductDetailSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    name = serializers.CharField()
    subtitle = serializers.CharField()
    description = serializers.CharField()
    main_image = serializers.CharField()
    price_min = serializers.CharField()
    price_max = serializers.CharField()
    sales_count = serializers.IntegerField()
    category = serializers.DictField()
    images = serializers.ListField(child=serializers.DictField())
    skus = SkuPublicSerializer(many=True)
    review_summary = serializers.DictField()
    created_at = serializers.DateTimeField()


class ProductSuggestSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    name = serializers.CharField()
    price_min = serializers.CharField()
    main_image = serializers.CharField()
