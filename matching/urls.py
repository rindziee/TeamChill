from django.urls import path

from . import views

app_name = "matching"
urlpatterns = [
    path("", views.swipe, name="swipe"),
    path("api/queue/", views.api_queue, name="api_queue"),
    path("api/swipe/", views.api_swipe, name="api_swipe"),
]
