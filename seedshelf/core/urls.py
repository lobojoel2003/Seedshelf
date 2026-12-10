from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("staff/", views.dashboard, name="dashboard"),
    path("staff/search/", views.search, name="search"),
    path("healthz", views.healthz, name="healthz"),
]
