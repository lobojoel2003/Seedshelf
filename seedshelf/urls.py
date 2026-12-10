"""Seedshelf URL configuration.

/                     public catalog home
/catalog/, /l/<code>/ public pages (the label QR code opens /l/<code>/)
/kiosk/               self-service kiosk (PWA)
/staff/...            volunteer and staff screens
/admin/               Django admin
/healthz              health check for load balancers and Docker
"""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

urlpatterns = [
    path("", include("seedshelf.core.urls")),
    path("", include("seedshelf.catalog.urls")),
    path("kiosk/", include("seedshelf.circulation.kiosk_urls")),
    path("staff/", include("seedshelf.circulation.urls")),
    path("staff/germination/", include("seedshelf.germination.urls")),
    path("staff/labels/", include("seedshelf.labels.urls")),
    path("staff/reports/", include("seedshelf.reports.urls")),
    path("staff/integrations/", include("seedshelf.integrations.urls")),
    path("accounts/login/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
