"""优惠券商城端出参结构（供 OpenAPI 契约使用）；管理端 DTO 见 `serializers_admin.py`。"""

from rest_framework import serializers

# ---------------------------------------------------------------------------
# 出参
# ---------------------------------------------------------------------------
COUPON_API_FIELDS = {
    "public_id": serializers.CharField(),
    "name": serializers.CharField(),
    "coupon_type": serializers.CharField(),
    "coupon_type_text": serializers.CharField(),
    "value": serializers.CharField(),
    "min_amount": serializers.CharField(),
    "per_user_limit": serializers.IntegerField(),
    "scope_type": serializers.CharField(),
    "scope_text": serializers.CharField(),
    "scope_summary": serializers.CharField(),
    "total_quantity": serializers.IntegerField(),
    "claimed_quantity": serializers.IntegerField(),
    "valid_from": serializers.DateTimeField(),
    "valid_to": serializers.DateTimeField(),
    "status": serializers.CharField(),
    "status_text": serializers.CharField(),
}


CouponBriefSerializer = type("CouponBriefSerializer", (serializers.Serializer,), COUPON_API_FIELDS)


class AvailableCouponSerializer(CouponBriefSerializer):
    claimed_by_me = serializers.IntegerField()
    can_claim = serializers.BooleanField()
    reason = serializers.CharField(allow_blank=True)


class CouponEvaluationSerializer(CouponBriefSerializer):
    user_coupon_id = serializers.CharField()
    status_text = serializers.CharField()
    claimed_at = serializers.DateTimeField()
    expires_at = serializers.DateTimeField()
    usable = serializers.BooleanField()
    reason = serializers.CharField(allow_blank=True)
    eligible_amount = serializers.CharField()
    discount_amount = serializers.CharField()
    shipping_amount = serializers.CharField()
    payable_amount = serializers.CharField()


class UserCouponSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    status = serializers.CharField()
    status_text = serializers.CharField()
    claimed_at = serializers.DateTimeField()
    used_at = serializers.DateTimeField(allow_null=True)
    expires_at = serializers.DateTimeField()
    order_no = serializers.CharField(allow_blank=True)
    coupon = CouponBriefSerializer()


class UserCouponCountsSerializer(serializers.Serializer):
    unused = serializers.IntegerField()
    used = serializers.IntegerField()
    expired = serializers.IntegerField()


class MyCouponsSerializer(serializers.Serializer):
    unused = UserCouponSerializer(many=True)
    used = UserCouponSerializer(many=True)
    expired = UserCouponSerializer(many=True)
    counts = UserCouponCountsSerializer()


class CouponScopeRefSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    name = serializers.CharField()


class OrderCouponSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    status = serializers.CharField()
    status_text = serializers.CharField()
    name = serializers.CharField()
    coupon_type = serializers.CharField()
    coupon_type_text = serializers.CharField()
    value = serializers.CharField()


class OrderCouponTrialSerializer(serializers.Serializer):
    order_no = serializers.CharField()
    items_amount = serializers.CharField()
    coupons = CouponEvaluationSerializer(many=True)
    coupon = OrderCouponSerializer(allow_null=True)
