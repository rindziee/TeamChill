from django.urls import path
from . import views

app_name = "chat"
urlpatterns = [
    path("", views.inbox, name="inbox"),
    # path("<int:pk>/", views.room, name="room"),
]
