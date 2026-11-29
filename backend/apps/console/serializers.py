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


class AuditLogListSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    operator_name = serializers.CharField()
    roles = serializers.ListField(child=serializers.CharField(), required=False)
    action = serializers.CharField()
    target_type = serializers.CharField()
    target_public_id = serializers.CharField()
    summary = serializers.CharField()
    result = serializers.CharField()
    ip = serializers.CharField(allow_null=True)
    request_id = serializers.CharField()
    created_at = serializers.DateTimeField()


class AuditLogDetailSerializer(AuditLogListSerializer):
    changes = serializers.DictField()
    user_agent = serializers.CharField()


class ExportCreateSerializer(serializers.Serializer):
    resource = serializers.ChoiceField(choices=("orders", "products", "payments"))
    filters = serializers.DictField(required=False, default=dict)


class ExportJobSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    resource = serializers.CharField()
    resource_label = serializers.CharField()
    status = serializers.CharField()
    status_text = serializers.CharField()
    row_count = serializers.IntegerField()
    error_message = serializers.CharField()
    filters = serializers.DictField()
    expires_at = serializers.DateTimeField()
    created_at = serializers.DateTimeField()
    finished_at = serializers.DateTimeField(allow_null=True)
    downloadable = serializers.BooleanField()
