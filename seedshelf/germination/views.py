"""The germination helper: a guided 10-seed paper-towel test."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from seedshelf.catalog.models import SeedLot
from seedshelf.core.models import LibraryProfile

from . import services
from .forms import CountForm, FinishForm, StartTestForm
from .models import GerminationTest


@login_required
def test_list(request: HttpRequest) -> HttpResponse:
    running = list(
        GerminationTest.objects.filter(status=GerminationTest.Status.RUNNING)
        .select_related("lot__variety__crop")
        .prefetch_related("counts")
        .order_by("started_on")
    )
    running.sort(key=lambda test: (not test.is_due, test.started_on))
    running_lot_ids = {test.lot_id for test in running}
    to_test = (
        SeedLot.objects.filter(status=SeedLot.Status.TESTING)
        .exclude(pk__in=running_lot_ids)
        .select_related("variety__crop")
    )
    retest = [
        lot
        for lot in SeedLot.objects.filter(status=SeedLot.Status.AVAILABLE)
        .exclude(pk__in=running_lot_ids)
        .select_related("variety__crop")
        if lot.retest_due
    ]
    recent = (
        GerminationTest.objects.exclude(status=GerminationTest.Status.RUNNING)
        .select_related("lot__variety__crop")
        .order_by("-completed_on", "-pk")[:15]
    )
    return render(
        request,
        "germination/test_list.html",
        {"running": running, "to_test": to_test, "retest": retest, "recent": recent},
    )


@login_required
def test_start(request: HttpRequest, code: str) -> HttpResponse:
    lot = get_object_or_404(SeedLot.objects.select_related("variety__crop"), code=code)
    running = lot.germination_tests.filter(status=GerminationTest.Status.RUNNING).first()
    if running:
        messages.info(request, "This lot already has a test in progress.")
        return redirect(running)
    form = StartTestForm(request.POST or None, initial={"started_on": timezone.localdate()})
    if request.method == "POST" and form.is_valid():
        test = services.start_test(
            lot,
            seeds_sown=form.cleaned_data["seeds_sown"],
            method=form.cleaned_data["method"],
            started_on=form.cleaned_data["started_on"],
            user=request.user,
        )
        first = test.first_check_on
        messages.success(request, f"Test started. First check on {first:%A}, {first:%B} {first.day}.")
        return redirect(test)
    return render(request, "germination/test_start.html", {"lot": lot, "crop": lot.crop, "form": form})


@login_required
def test_detail(request: HttpRequest, pk: int) -> HttpResponse:
    test = get_object_or_404(GerminationTest.objects.select_related("lot__variety__crop", "tested_by"), pk=pk)
    today = timezone.localdate()
    count_form = CountForm(
        request.POST if request.POST.get("action") == "count" else None,
        initial={"counted_on": today, "sprouted": test.latest_count},
    )
    finish_form = FinishForm(
        request.POST if request.POST.get("action") == "finish" else None,
        initial={"germinated": test.latest_count},
    )
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "count" and count_form.is_valid():
                services.record_count(
                    test,
                    count_form.cleaned_data["sprouted"],
                    counted_on=count_form.cleaned_data["counted_on"],
                    note=count_form.cleaned_data["note"],
                )
                messages.success(request, "Count saved.")
                return redirect(test)
            if action == "finish" and finish_form.is_valid():
                result = services.complete_test(
                    test, finish_form.cleaned_data["germinated"], user=request.user
                )
                messages.success(
                    request,
                    f"{result.rate}% germination: {result.interpretation.headline.lower()}. "
                    "The lot's labels are in the print queue.",
                )
                return redirect(test)
            if action == "abandon":
                services.abandon_test(test, note=request.POST.get("note", ""))
                messages.info(request, "Test abandoned.")
                return redirect(test)
        except services.GerminationError as exc:
            messages.error(request, str(exc))
            return redirect(test)

    counts = list(test.counts.all())
    schedule = []
    counted_days = {count.counted_on: count for count in counts}
    for day in test.check_schedule():
        schedule.append(
            {
                "day": day,
                "day_number": (day - test.started_on).days,
                "count": counted_days.get(day),
                "is_today": day == today,
                "is_past": day < today,
                "is_final": day == test.final_check_on,
            }
        )
    interpretation = None
    if test.rate is not None:
        interpretation = services.interpret(test.rate, LibraryProfile.get().min_germination_rate)
    return render(
        request,
        "germination/test_detail.html",
        {
            "test": test,
            "lot": test.lot,
            "crop": test.lot.crop,
            "counts": counts,
            "schedule": schedule,
            "count_form": count_form,
            "finish_form": finish_form,
            "interpretation": interpretation,
            "seeds": range(test.seeds_sown) if test.seeds_sown <= 50 else range(0),
            "sprouted": test.germinated if test.germinated is not None else test.latest_count,
        },
    )
