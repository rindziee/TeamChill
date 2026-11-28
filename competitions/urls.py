from django.urls import path
from . import views

app_name = "competitions"
urlpatterns = [
    path("select/", views.select, name="select"),
]
