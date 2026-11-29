"""订单管理端 DTO：订单列表（含用户）与发货入参（T1.3）。"""

from rest_framework import serializers

from apps.orders.serializers import OrderBriefSerializer, OrderUserSerializer


class AdminOrderBriefSerializer(OrderBriefSerializer):
    user = OrderUserSerializer()


class ShipOrderSerializer(serializers.Serializer):
    tracking_no = serializers.RegexField(
        r"^[A-Za-z0-9-]{5,40}$",
        error_messages={"invalid": "运单号需为 5–40 位字母、数字或短横线"},
    )
