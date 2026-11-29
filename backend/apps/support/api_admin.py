"""客服管理端 HTTP 适配层（T1.1 / T1.2 / T1.6）。"""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.console.audit import Actor
from apps.console.permissions import HasConsolePermission, IsConsoleUser
from apps.support import selectors, services
from apps.support.models import SupportConversation
from apps.support.serializers import MessageSendSerializer, SupportMessageSerializer
from apps.support.serializers_admin import (
    AdminSupportConversationSerializer,
    AdminSupportMessageListSerializer,
)

ADMIN_QUEUE_PARAMS = [
    OpenApiParameter("status", str, description="WAITING/ACTIVE/CLOSED/ALL，缺省为未关闭"),
    OpenApiParameter("keyword", str, description="用户昵称、用户名或订单号关键词"),
    OpenApiParameter("page", int, description="页码，从 1 开始"),
    OpenApiParameter("page_size", int, description="每页条数，最大 100"),
]


class AdminConversationListView(generics.GenericAPIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"GET": ("support.view_conversation",)}
    serializer_class = AdminSupportConversationSerializer
    queryset = SupportConversation.objects.none()

    @extend_schema(
        summary="客服会话队列",
        description="按最近消息时间升序返回先到先服务队列，支持状态与关键词筛选。",
        parameters=ADMIN_QUEUE_PARAMS,
        responses={200: AdminSupportConversationSerializer(many=True)},
    )
    def get(self, request):
        queryset = selectors.admin_conversation_queryset(request.query_params)
        page = self.paginate_queryset(queryset)
        data = [selectors.conversation_payload(item, admin=True) for item in page]
        return self.get_paginated_response(data)


class AdminConversationMessageView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {
        "GET": ("support.view_conversation",),
        "POST": ("support.reply_conversation",),
    }

    @extend_schema(
        summary="管理端会话消息历史",
        description="客服读取会话消息，传入 after 做增量拉取；返回管理端用户资料视图。",
        parameters=[OpenApiParameter("after", str, description="上批最后一条消息 public_id")],
        responses={200: AdminSupportMessageListSerializer},
    )
    def get(self, request, public_id: str):
        conversation, messages = services.list_messages(
            request.user, public_id, request.query_params.get("after", "")
        )
        return Response(
            {
                "conversation": selectors.conversation_payload(conversation, admin=True),
                "messages": [selectors.message_payload(item) for item in messages],
                "next_after": messages[-1].public_id if messages else "",
            }
        )

    @extend_schema(
        summary="管理端回复会话",
        description="客服回复需已接管该会话；会话关闭后只读。",
        request=MessageSendSerializer,
        responses={201: SupportMessageSerializer},
    )
    def post(self, request, public_id: str):
        serializer = MessageSendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = services.send_message(
            request.user, public_id, serializer.validated_data["content"]
        )
        return Response(selectors.message_payload(message), status=status.HTTP_201_CREATED)


class AdminConversationAssignView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("support.assign_conversation",)}

    @extend_schema(
        summary="接管客服会话",
        description="仅待接入会话可接管；条件更新保证并发下只有一人成功，其余返回 409。",
        request=None,
        responses={200: AdminSupportConversationSerializer},
    )
    def post(self, request, public_id: str):
        conversation = services.assign_conversation(
            request.user, public_id, actor=Actor.from_request(request)
        )
        return Response(selectors.conversation_payload(conversation, admin=True))


class AdminConversationCloseView(APIView):
    permission_classes = [IsConsoleUser, HasConsolePermission]
    required_perms = {"POST": ("support.assign_conversation",)}

    @extend_schema(
        summary="关闭客服会话",
        description="关闭后双方只读，并写入一条系统消息；重复关闭幂等返回当前会话。",
        request=None,
        responses={200: AdminSupportConversationSerializer},
    )
    def post(self, request, public_id: str):
        conversation = services.close_conversation(
            request.user, public_id, actor=Actor.from_request(request)
        )
        return Response(selectors.conversation_payload(conversation, admin=True))
