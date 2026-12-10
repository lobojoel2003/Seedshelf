from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("catalog/", views.public_catalog, name="public_catalog"),
    path("catalog/<slug:slug>/", views.public_variety, name="public_variety"),
    path("l/<str:code>/", views.lot_public, name="lot_public"),
    path("staff/varieties/", views.variety_list, name="variety_list"),
    path("staff/varieties/new/", views.VarietyCreateView.as_view(), name="variety_create"),
    path("staff/varieties/<slug:slug>/", views.variety_detail, name="variety_detail"),
    path("staff/varieties/<slug:slug>/edit/", views.VarietyUpdateView.as_view(), name="variety_edit"),
    path("staff/lots/", views.lot_list, name="lot_list"),
    path("staff/lots/new/", views.LotCreateView.as_view(), name="lot_create"),
    path("staff/lots/<str:code>/", views.lot_detail, name="lot_detail"),
    path("staff/lots/<str:code>/edit/", views.LotUpdateView.as_view(), name="lot_edit"),
    path("staff/crops/", views.crop_list, name="crop_list"),
]
