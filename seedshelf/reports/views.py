"""The end-of-season report, on screen, printable and as CSV."""

from __future__ import annotations

import csv

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from seedshelf.circulation.models import Loan, SeedReturn
from seedshelf.core.models import LibraryProfile

from .services import available_seasons, season_report


def _year(request: HttpRequest) -> int:
    value = request.GET.get("year", "")
    return int(value) if value.isdigit() else timezone.localdate().year


@login_required
def season(request: HttpRequest) -> HttpResponse:
    year = _year(request)
    seasons = available_seasons()
    if year not in seasons:
        seasons = sorted({*seasons, year}, reverse=True)
    report = season_report(year, threshold=LibraryProfile.get().min_germination_rate)
    return render(request, "reports/season.html", {"report": report, "seasons": seasons, "year": year})


@login_required
def season_csv(request: HttpRequest, year: int, kind: str) -> HttpResponse:
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="seedshelf-{kind}-{year}.csv"'
    writer = csv.writer(response)
    if kind == "loans":
        writer.writerow(
            [
                "receipt",
                "date",
                "channel",
                "borrower_card",
                "anonymous_area",
                "crop",
                "variety",
                "lot",
                "packets",
                "status",
                "due_on",
            ]
        )
        loans = (
            Loan.objects.filter(checkout__season=year)
            .select_related("checkout__borrower", "lot__variety__crop")
            .order_by("checkout__created_at")
        )
        for loan in loans:
            checkout = loan.checkout
            writer.writerow(
                [
                    checkout.code,
                    timezone.localtime(checkout.created_at).date().isoformat(),
                    checkout.channel,
                    checkout.borrower.masked_card if checkout.borrower_id else "",
                    checkout.neighborhood,
                    loan.lot.crop.name,
                    loan.lot.variety.name,
                    loan.lot.code,
                    loan.packets,
                    loan.status,
                    loan.due_on.isoformat(),
                ]
            )
    elif kind == "returns":
        writer.writerow(
            [
                "code",
                "date",
                "crop",
                "variety",
                "outcome",
                "amount",
                "grade",
                "may_be_crossed",
                "status",
                "rating",
                "grown_in",
                "grower_notes",
                "new_lot",
            ]
        )
        returns = SeedReturn.objects.filter(season=year).select_related("variety__crop", "resulting_lot")
        for item in returns.order_by("submitted_at"):
            writer.writerow(
                [
                    item.code,
                    timezone.localtime(item.submitted_at).date().isoformat(),
                    item.variety.crop.name,
                    item.variety.name,
                    item.outcome,
                    item.amount,
                    item.grade,
                    "yes" if item.may_be_crossed else "no",
                    item.status,
                    item.rating or "",
                    item.grown_in,
                    item.grower_notes,
                    item.resulting_lot.code if item.resulting_lot else "",
                ]
            )
    else:
        raise Http404
    return response
