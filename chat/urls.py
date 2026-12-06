from django.urls import path

from . import views

app_name = "chat"
urlpatterns = [
    path("", views.inbox, name="inbox"),
    # --- API JSON (dipanggil JS di inbox.html) ---
    path("api/rooms/", views.api_rooms, name="api_rooms"),
    path("api/rooms/<int:room_id>/messages/", views.api_messages, name="api_messages"),
    path("api/rooms/<int:room_id>/send/", views.api_send, name="api_send"),
    path("api/rooms/<int:room_id>/typing/", views.api_typing, name="api_typing"),
    path("api/messages/<int:message_id>/react/", views.api_react, name="api_react"),
    path("api/contacts/", views.api_contacts, name="api_contacts"),
    path("api/dm/", views.api_dm, name="api_dm"),
]
