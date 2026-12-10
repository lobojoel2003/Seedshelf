"""Label print queue and label files (PDF for sheet and thermal stock, ZPL for Zebra)."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from seedshelf.catalog.models import SeedLot
from seedshelf.core.models import LibraryProfile

from .content import label_for, public_base_url
from .formats import DEFAULT_FORMAT, FORMATS, get_format
from .render import render_pdf, render_zpl
from .signout import render_signout_sheet

MAX_LABELS = 2000


@login_required
def queue(request: HttpRequest) -> HttpResponse:
    queued = list(
        SeedLot.objects.filter(labels_need_reprint=True, status=SeedLot.Status.AVAILABLE).select_related(
            "variety__crop"
        )
    )
    extra_codes = [code.strip().upper() for code in request.GET.getlist("lot") if code.strip()]
    queued_codes = {lot.code for lot in queued}
    extra = list(
        SeedLot.objects.filter(code__in=extra_codes)
        .exclude(code__in=queued_codes)
        .select_related("variety__crop")
    )
    lots = extra + queued
    preselected = set(extra_codes) or {lot.code for lot in queued}
    return render(
        request,
        "labels/queue.html",
        {
            "lots": lots,
            "preselected": preselected,
            "formats": FORMATS.values(),
            "default_format": request.GET.get("format", DEFAULT_FORMAT),
        },
    )


def _requested_labels(request: HttpRequest) -> list[tuple[SeedLot, int]]:
    params = request.GET
    codes = [code.strip().upper() for code in params.getlist("lot") if code.strip()]
    lots = {lot.code: lot for lot in SeedLot.objects.filter(code__in=codes).select_related("variety__crop")}
    requested, total = [], 0
    for code in codes:
        lot = lots.get(code)
        if lot is None:
            continue
        try:
            copies = int(params.get(f"copies-{code}", "1"))
        except ValueError:
            copies = 1
        copies = max(0, min(copies, MAX_LABELS - total))
        if copies:
            requested.append((lot, copies))
            total += copies
    return requested


@login_required
def print_labels(request: HttpRequest) -> HttpResponse:
    fmt = get_format(request.GET.get("format"))
    requested = _requested_labels(request)
    if not requested:
        messages.warning(request, "Choose at least one lot to print.")
        return redirect("labels:queue")
    profile = LibraryProfile.get()
    base_url = public_base_url(request)
    labels = [label_for(lot, base_url, profile) for lot, copies in requested for _ in range(copies)]
    stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
    if fmt.kind == "zpl":
        response = HttpResponse(render_zpl(labels, fmt), content_type="text/plain; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="seedshelf-labels-{stamp}.zpl"'
        return response
    try:
        skip = int(request.GET.get("skip", "0"))
    except ValueError:
        skip = 0
    pdf = render_pdf(labels, fmt, skip=skip, outline=request.GET.get("outline") == "1")
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="seedshelf-labels-{fmt.key}-{stamp}.pdf"'
    return response


@login_required
@require_POST
def mark_printed(request: HttpRequest) -> HttpResponse:
    codes = [code.strip().upper() for code in request.POST.getlist("lot") if code.strip()]
    updated = SeedLot.objects.filter(code__in=codes).update(labels_need_reprint=False)
    messages.success(request, f"Marked {updated} lot{'s' if updated != 1 else ''} as printed.")
    return redirect("labels:queue")


@login_required
def signout_sheet(request: HttpRequest) -> HttpResponse:
    pdf = render_signout_sheet(LibraryProfile.get().name)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = 'inline; filename="seed-sign-out-sheet.pdf"'
    return response
