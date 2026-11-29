"""客服管理端路由，由 `urls.py` 合并挂载。"""

from django.urls import path

from apps.support import api_admin as api

urlpatterns = [
    path(
        "admin/support/conversations/",
        api.AdminConversationListView.as_view(),
        name="admin-conversation-list",
    ),
    path(
        "admin/support/conversations/<str:public_id>/messages/",
        api.AdminConversationMessageView.as_view(),
        name="admin-conversation-messages",
    ),
    path(
        "admin/support/conversations/<str:public_id>/assign/",
        api.AdminConversationAssignView.as_view(),
        name="admin-conversation-assign",
    ),
    path(
        "admin/support/conversations/<str:public_id>/close/",
        api.AdminConversationCloseView.as_view(),
        name="admin-conversation-close",
    ),
]
