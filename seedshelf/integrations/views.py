"""Integrations page: Koha status, connection test and MARCXML export."""

from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from seedshelf.catalog.models import Variety
from seedshelf.labels.content import public_base_url

from . import koha
from .marc import export_marcxml


@login_required
def home(request: HttpRequest) -> HttpResponse:
    config = settings.KOHA
    auth = (
        "OAuth2 client credentials"
        if config["CLIENT_ID"]
        else ("Basic auth" if config["USERNAME"] else "None")
    )
    return render(
        request,
        "integrations/home.html",
        {
            "koha_configured": koha.is_configured(),
            "koha_url": config["API_URL"],
            "koha_auth": auth,
            "koha_fail_open": config["FAIL_OPEN"],
            "koha_item_type": config["ITEM_TYPE"],
            "variety_count": Variety.objects.count(),
        },
    )


@login_required
@require_POST
def koha_test(request: HttpRequest) -> HttpResponse:
    client = koha.get_client()
    if client is None:
        messages.warning(request, "Koha isn't configured. Set KOHA_API_URL first.")
        return redirect("integrations:home")
    try:
        client.get("patrons", {"_per_page": "1"})
    except koha.KohaError as exc:
        messages.error(request, f"Koha connection failed: {exc}")
    else:
        messages.success(request, "Connected to Koha and read the patrons endpoint.")
    return redirect("integrations:home")


@login_required
def marcxml(request: HttpRequest) -> HttpResponse:
    varieties = Variety.objects.select_related("crop").order_by("crop__name", "name")
    data = export_marcxml(varieties, public_base_url(request))
    response = HttpResponse(data, content_type="application/marcxml+xml")
    stamp = timezone.localdate().isoformat()
    response["Content-Disposition"] = f'attachment; filename="seedshelf-varieties-{stamp}.marcxml"'
    return response
