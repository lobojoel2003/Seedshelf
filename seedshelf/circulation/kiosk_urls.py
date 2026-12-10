from django.urls import path

from . import kiosk

app_name = "kiosk"

urlpatterns = [
    path("", kiosk.app, name="app"),
    path("enroll/", kiosk.enroll, name="enroll"),
    path("manifest.webmanifest", kiosk.manifest, name="manifest"),
    path("sw.js", kiosk.service_worker, name="service_worker"),
    path("api/catalog/", kiosk.api_catalog, name="api_catalog"),
    path("api/identify/", kiosk.api_identify, name="api_identify"),
    path("api/checkout/", kiosk.api_checkout, name="api_checkout"),
    path("api/loans/", kiosk.api_loans, name="api_loans"),
    path("api/questions/<int:variety_id>/", kiosk.api_questions, name="api_questions"),
    path("api/return/", kiosk.api_return, name="api_return"),
]
