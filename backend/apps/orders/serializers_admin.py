"""订单管理端 DTO：订单列表/详情（含用户）、发货、退款与批量入参（T1.3 / C4）。"""

from rest_framework import serializers

from apps.orders.serializers import (
    OrderBriefSerializer,
    OrderDetailSerializer,
    OrderUserSerializer,
)


class AdminOrderBriefSerializer(OrderBriefSerializer):
    user = OrderUserSerializer()


class AdminOrderDetailSerializer(OrderDetailSerializer):
    user = OrderUserSerializer()


class ShipOrderSerializer(serializers.Serializer):
    tracking_no = serializers.RegexField(
        r"^[A-Za-z0-9-]{5,40}$",
        error_messages={"invalid": "运单号需为 5–40 位字母、数字或短横线"},
    )


class RefundOrderSerializer(serializers.Serializer):
    reason = serializers.CharField(
        max_length=100,
        allow_blank=False,
        trim_whitespace=True,
        error_messages={"blank": "退款原因必填"},
    )


class BatchOrderActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=("ship",), error_messages={"invalid_choice": "不支持的批量动作"}
    )
    ids = serializers.ListField(
        child=serializers.CharField(max_length=32),
        allow_empty=False,
        error_messages={"empty": "请选择至少一条记录"},
    )
    params = serializers.DictField(required=False, default=dict)


class BatchFailureSerializer(serializers.Serializer):
    id = serializers.CharField()
    code = serializers.CharField()
    message = serializers.CharField()


class BatchOrderResultSerializer(serializers.Serializer):
    succeeded = serializers.ListField(child=serializers.CharField())
    failed = BatchFailureSerializer(many=True)
