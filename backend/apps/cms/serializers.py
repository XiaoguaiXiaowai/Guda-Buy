"""CMS 商城端入参校验与出参序列化；管理端 DTO 见 `serializers_admin.py`。"""

from rest_framework import serializers


# ---------------------------------------------------------------------------
# 前台输出
# ---------------------------------------------------------------------------
class CmsSectionBriefSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    name = serializers.CharField()
    slug = serializers.CharField()


class CmsPagePublicSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    slug = serializers.CharField()
    title = serializers.CharField()
    content = serializers.CharField()
    seo_title = serializers.CharField()
    seo_description = serializers.CharField()
    section = CmsSectionBriefSerializer()
    published_at = serializers.DateTimeField(allow_null=True)
    updated_at = serializers.DateTimeField()


class CmsBannerPublicSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    position = serializers.CharField()
    title = serializers.CharField()
    image = serializers.CharField()
    link_url = serializers.CharField()
    sort_weight = serializers.IntegerField()


class CmsAnnouncementPublicSerializer(serializers.Serializer):
    public_id = serializers.CharField()
    title = serializers.CharField()
    content = serializers.CharField()
    level = serializers.CharField()
    published_at = serializers.DateTimeField(allow_null=True)


class CmsHomeSerializer(serializers.Serializer):
    banners = CmsBannerPublicSerializer(many=True)
    announcements = CmsAnnouncementPublicSerializer(many=True)
    recommended_products = serializers.ListField(child=serializers.DictField())
    generated_at = serializers.DateTimeField()
