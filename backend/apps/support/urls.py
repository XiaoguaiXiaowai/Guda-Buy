"""客服路由，统一挂载在 /api/v1/；管理端路由见 `urls_admin.py`。"""

from django.urls import path

from apps.support import api
from apps.support.urls_admin import urlpatterns as admin_urlpatterns

app_name = "support"

urlpatterns = [
    path(
        "support/conversations/",
        api.MyConversationListView.as_view(),
        name="conversation-list",
    ),
    path(
        "support/conversations/<str:public_id>/messages/",
        api.ConversationMessageView.as_view(),
        name="conversation-messages",
    ),
]

urlpatterns += admin_urlpatterns
