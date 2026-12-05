from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    
    path("login/", views.sso_login, name="login"),
    path("login/password/", auth_views.LoginView.as_view(
    template_name="accounts/login.html"), name="login_password"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("profile/", views.profile_detail, name="profile"),
]
