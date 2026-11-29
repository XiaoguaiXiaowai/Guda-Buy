"""支付管理端 DTO：支付流水列表（T1.3）。"""

from rest_framework import serializers

from apps.payments.serializers import PaymentDetailSerializer


class AdminPaymentSerializer(PaymentDetailSerializer):
    order_status = serializers.CharField()
    order_status_text = serializers.CharField()
    username = serializers.CharField()
