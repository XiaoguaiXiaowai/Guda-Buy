"""管理控制台权限快照 DTO（架构文档 6.4）。"""

from rest_framework import serializers


class AdminMenuSerializer(serializers.Serializer):
    key = serializers.CharField()
    title = serializers.CharField()
    path = serializers.CharField()
    icon = serializers.CharField(allow_null=True)
    permission = serializers.CharField(allow_null=True)
    children = serializers.ListField(child=serializers.DictField(), default=list)


class AdminSnapshotUserSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    nickname = serializers.CharField()
    email = serializers.EmailField()
    roles = serializers.ListField(child=serializers.CharField())


class AdminSnapshotSerializer(serializers.Serializer):
    user = AdminSnapshotUserSerializer()
    permissions = serializers.ListField(child=serializers.CharField())
    menus = AdminMenuSerializer(many=True)
