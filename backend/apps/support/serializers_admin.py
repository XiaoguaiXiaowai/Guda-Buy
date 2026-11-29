"""客服管理端 DTO：队列会话（含脱敏用户资料）与消息历史（T1.3）。"""

from rest_framework import serializers

from apps.support.serializers import (
    SupportConversationSerializer,
    SupportMessageSerializer,
)


class SupportUserSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    nickname = serializers.CharField()
    username = serializers.CharField()
    created_at = serializers.DateTimeField()
    last_login_at = serializers.DateTimeField(allow_null=True)


class AdminSupportConversationSerializer(SupportConversationSerializer):
    user = SupportUserSerializer()
    agent_public_id = serializers.CharField(allow_blank=True)


class AdminSupportMessageListSerializer(serializers.Serializer):
    conversation = AdminSupportConversationSerializer()
    messages = SupportMessageSerializer(many=True)
    next_after = serializers.CharField(allow_blank=True)
