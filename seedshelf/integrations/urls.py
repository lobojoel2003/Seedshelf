from django.urls import path

from . import views

app_name = "integrations"

urlpatterns = [
    path("", views.home, name="home"),
    path("koha/test/", views.koha_test, name="koha_test"),
    path("marcxml/", views.marcxml, name="marcxml"),
]
