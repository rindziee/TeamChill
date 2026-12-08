from django.urls import path

from . import views

app_name = "teams"
urlpatterns = [
    path("", views.team_list, name="list"),
    path("create/", views.team_create, name="create"),
    path("<int:pk>/join/", views.team_join, name="join"),
    path("<int:pk>/leave/", views.team_leave, name="leave"),
    path("<int:pk>/delete/", views.team_delete, name="delete"),
    path("request/<int:pk>/accept/", views.request_accept, name="request_accept"),
    path("request/<int:pk>/reject/", views.request_reject, name="request_reject"),
]
