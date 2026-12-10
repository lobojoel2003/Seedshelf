from django.urls import path

from . import views

app_name = "germination"

urlpatterns = [
    path("", views.test_list, name="test_list"),
    path("start/<str:code>/", views.test_start, name="test_start"),
    path("<int:pk>/", views.test_detail, name="test_detail"),
]
