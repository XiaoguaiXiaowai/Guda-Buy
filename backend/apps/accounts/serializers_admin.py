"""用户与角色管理端 DTO（C5）。

列表与详情只返回脱敏后的手机号、邮箱，永不输出密码哈希等敏感字段。
"""

from rest_framework import serializers


class AdminUserListSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    username = serializers.CharField()
    nickname = serializers.CharField()
    email = serializers.CharField(help_text="已脱敏邮箱")
    phone = serializers.CharField(help_text="已脱敏手机号，未设置为空串")
    roles = serializers.ListField(child=serializers.CharField())
    is_active = serializers.BooleanField()
    last_login_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()


class AdminUserDetailSerializer(AdminUserListSerializer):
    gender_label = serializers.CharField()
    is_superuser = serializers.BooleanField()


class UserStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class UserRolesSerializer(serializers.Serializer):
    roles = serializers.ListField(child=serializers.CharField(max_length=32), allow_empty=True)


class RolePermissionUpdateSerializer(serializers.Serializer):
    permissions = serializers.ListField(
        child=serializers.CharField(max_length=100), allow_empty=True
    )


class AdminRoleSerializer(serializers.Serializer):
    name = serializers.CharField()
    label = serializers.CharField()
    member_count = serializers.IntegerField()
    permissions = serializers.ListField(child=serializers.CharField())
    editable = serializers.BooleanField()


class AdminPermissionItemSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()


class AdminPermissionGroupSerializer(serializers.Serializer):
    app_label = serializers.CharField()
    label = serializers.CharField()
    permissions = AdminPermissionItemSerializer(many=True)


class AdminRoleCatalogSerializer(serializers.Serializer):
    roles = AdminRoleSerializer(many=True)
    permission_groups = AdminPermissionGroupSerializer(many=True)
