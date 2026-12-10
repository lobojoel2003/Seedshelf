from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.season, name="season"),
    path("<int:year>/<slug:kind>.csv", views.season_csv, name="season_csv"),
]
