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


class DashboardMetricsSerializer(serializers.Serializer):
    today_orders = serializers.IntegerField()
    today_gmv = serializers.DecimalField(max_digits=14, decimal_places=2)
    pending_shipment = serializers.IntegerField()
    pending_reviews = serializers.IntegerField()
    open_conversations = serializers.IntegerField()
    low_stock = serializers.IntegerField()
    new_users = serializers.IntegerField()


class DashboardTodoSerializer(serializers.Serializer):
    key = serializers.CharField()
    title = serializers.CharField()
    count = serializers.IntegerField()
    path = serializers.CharField()


class DashboardSummarySerializer(serializers.Serializer):
    generated_at = serializers.DateTimeField()
    metrics = DashboardMetricsSerializer()
    todos = DashboardTodoSerializer(many=True)
