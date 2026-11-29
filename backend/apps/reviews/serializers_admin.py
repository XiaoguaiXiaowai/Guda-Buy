"""评价管理端 DTO：审核列表出参与驳回入参（T1.3）。

管理端只暴露昵称与用户名，不返回手机号、邮箱等敏感字段。
"""

from rest_framework import serializers

from apps.reviews.serializers import ReviewImageSerializer


class ReviewRejectSerializer(serializers.Serializer):
    reject_reason = serializers.CharField(
        max_length=100,
        trim_whitespace=True,
        help_text="驳回原因，必填",
    )


class AdminReviewUserSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    nickname = serializers.CharField()
    username = serializers.CharField()


class AdminReviewProductSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    name = serializers.CharField()


class AdminReviewSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    order_no = serializers.CharField()
    user = AdminReviewUserSerializer()
    product = AdminReviewProductSerializer()
    sku_spec = serializers.CharField()
    rating = serializers.IntegerField()
    content = serializers.CharField()
    status = serializers.CharField()
    status_text = serializers.CharField()
    reject_reason = serializers.CharField(allow_blank=True)
    is_anonymous = serializers.BooleanField()
    images = ReviewImageSerializer(many=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
