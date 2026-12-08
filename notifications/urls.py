from django.urls import path
from . import views

app_name = "notifications"
urlpatterns = [
    path("", views.notification_list, name="list"),
    path("read-all/", views.mark_all_read, name="read_all"),
    path("<int:pk>/open/", views.open_notification, name="open"),
    path("<int:pk>/delete/", views.delete_notification, name="delete"),
    path("setting/<str:key>/", views.toggle_setting, name="toggle"),
    path("clear-read/", views.clear_read, name="clear_read"),
]
