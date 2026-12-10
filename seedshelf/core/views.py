"""Home page, staff dashboard, search and health check."""

from __future__ import annotations

from itertools import groupby

from django.contrib.auth.decorators import login_required
from django.db import connection
from django.db.models import Q, Sum
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from seedshelf.catalog.models import SeedLot, Variety
from seedshelf.circulation.models import Borrower, Checkout, Loan, SeedReturn
from seedshelf.core import codes
from seedshelf.germination.models import GerminationTest
from seedshelf.germination.services import due_tests
from seedshelf.version import build_info

from .models import LibraryProfile


def home(request: HttpRequest) -> HttpResponse:
    varieties = Variety.objects.in_stock().select_related("crop").order_by("crop__name", "name")
    groups = [(crop, list(items)) for crop, items in groupby(varieties, key=lambda variety: variety.crop)]
    totals = SeedLot.objects.filter(status=SeedLot.Status.AVAILABLE).aggregate(packets=Sum("packets_on_hand"))
    year = timezone.localdate().year
    context = {
        "groups": groups,
        "variety_count": sum(len(items) for _, items in groups),
        "packet_count": totals["packets"] or 0,
        "returned_lots": SeedLot.objects.filter(source=SeedLot.Source.RETURN).count(),
        "growers_this_year": Checkout.objects.filter(season=year).count(),
    }
    return render(request, "public/home.html", context)


@login_required
def dashboard(request: HttpRequest) -> HttpResponse:
    profile = LibraryProfile.get()
    year = timezone.localdate().year
    available = SeedLot.objects.filter(status=SeedLot.Status.AVAILABLE)
    season_loans = Loan.objects.filter(checkout__season=year)
    loan_count = season_loans.count()
    returned = season_loans.filter(status=Loan.Status.RETURNED).count()

    varieties = list(Variety.objects.with_stock().select_related("crop").prefetch_related("lots"))
    low_stock = [
        variety
        for variety in varieties
        if variety.packets_available <= profile.low_stock_threshold
        and any(lot.status != SeedLot.Status.RETIRED for lot in variety.lots.all())
    ]
    low_stock.sort(key=lambda variety: (variety.packets_available, variety.name))

    running_lot_ids = GerminationTest.objects.filter(status=GerminationTest.Status.RUNNING).values_list(
        "lot_id", flat=True
    )
    awaiting_test = (
        SeedLot.objects.filter(status=SeedLot.Status.TESTING)
        .exclude(pk__in=running_lot_ids)
        .select_related("variety__crop")
    )
    retest = [
        lot
        for lot in available.exclude(pk__in=running_lot_ids).select_related("variety__crop")
        if lot.retest_due or lot.past_viability
    ]

    activity = []
    for checkout in Checkout.objects.select_related("borrower").prefetch_related("loans__lot__variety")[:8]:
        activity.append(("checkout", checkout.created_at, checkout))
    for seed_return in SeedReturn.objects.select_related("variety__crop", "borrower")[:8]:
        activity.append(("return", seed_return.submitted_at, seed_return))
    activity.sort(key=lambda item: item[1], reverse=True)

    context = {
        "year": year,
        "stats": {
            "packets": available.aggregate(total=Sum("packets_on_hand"))["total"] or 0,
            "varieties": sum(1 for variety in varieties if variety.packets_available > 0),
            "packets_lent": season_loans.aggregate(total=Sum("packets"))["total"] or 0,
            "loans": loan_count,
            "return_rate": round(100 * returned / loan_count) if loan_count else None,
            "returned": returned,
        },
        "returns_waiting": SeedReturn.objects.filter(status=SeedReturn.Status.SUBMITTED)
        .select_related("variety__crop", "borrower")
        .order_by("submitted_at")[:6],
        "tests_due": due_tests(),
        "awaiting_test": awaiting_test[:8],
        "awaiting_test_count": awaiting_test.count(),
        "retest": retest[:6],
        "retest_count": len(retest),
        "labels_to_print": SeedLot.objects.filter(
            labels_need_reprint=True, status=SeedLot.Status.AVAILABLE
        ).count(),
        "low_stock": low_stock[:8],
        "activity": activity[:10],
        "overdue": Loan.objects.filter(status=Loan.Status.OUT, due_on__lt=timezone.localdate()).count(),
    }
    return render(request, "core/dashboard.html", context)


@login_required
def search(request: HttpRequest) -> HttpResponse:
    q = request.GET.get("q", "").strip()
    if not q:
        return redirect("core:dashboard")

    lot = SeedLot.objects.filter(code__iexact=q).first()
    if lot:
        return redirect(lot)
    checkout_code = codes.normalize_checkout_code(q)
    if checkout_code and (checkout := Checkout.objects.filter(code=checkout_code).first()):
        return redirect(checkout)
    return_code = codes.normalize_return_code(q) if q.upper().startswith("R") else None
    if return_code and (seed_return := SeedReturn.objects.filter(code=return_code).first()):
        return redirect(seed_return)
    borrower = Borrower.objects.filter(card_number=q).first()
    if borrower:
        return redirect(borrower)

    context = {
        "q": q,
        "varieties": Variety.objects.filter(
            Q(name__icontains=q) | Q(crop__name__icontains=q) | Q(crop__botanical_name__icontains=q)
        ).select_related("crop")[:20],
        "lots": SeedLot.objects.filter(
            Q(code__icontains=q) | Q(variety__name__icontains=q) | Q(source_name__icontains=q)
        ).select_related("variety__crop")[:20],
        "borrowers": Borrower.objects.filter(
            Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(card_number__icontains=q)
        )[:20],
    }
    return render(request, "core/search.html", context)


@never_cache
def healthz(request: HttpRequest) -> JsonResponse:
    info = build_info().as_dict()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # pragma: no cover - exercised only when the database is down
        return JsonResponse({"status": "error", "database": "unavailable", **info}, status=503)
    return JsonResponse({"status": "ok", "database": "ok", **info})
