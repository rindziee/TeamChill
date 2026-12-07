from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    path("login/", views.sso_login, name="login"),
    path("dev-login/", views.dev_login, name="dev_login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", views.profile_detail, name="profile"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("achievement/add/", views.achievement_add, name="achievement_add"),
    path("achievement/<int:pk>/delete/", views.achievement_delete, name="achievement_delete"),
]