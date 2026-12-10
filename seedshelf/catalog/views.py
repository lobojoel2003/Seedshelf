"""Public catalog pages (including the page a packet's QR code opens) and staff catalog screens."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.generic import CreateView, UpdateView

from seedshelf.circulation.models import Loan, SeedReturn
from seedshelf.labels.content import public_base_url

from .forms import SeedLotCreateForm, SeedLotUpdateForm, VarietyForm
from .models import Crop, SeedLot, Variety

# -- public -------------------------------------------------------------------


def public_catalog(request: HttpRequest) -> HttpResponse:
    varieties = Variety.objects.in_stock().select_related("crop").order_by("crop__name", "name")
    crop_code = request.GET.get("crop", "")
    difficulty = request.GET.get("difficulty", "")
    q = request.GET.get("q", "").strip()
    crops = Crop.objects.filter(pk__in=varieties.values("crop_id")).order_by("name")
    if crop_code:
        varieties = varieties.filter(crop__code=crop_code)
    if difficulty in Crop.Difficulty.values:
        varieties = varieties.filter(crop__difficulty=difficulty)
    if q:
        varieties = varieties.filter(
            Q(name__icontains=q) | Q(crop__name__icontains=q) | Q(description__icontains=q)
        )
    return render(
        request,
        "public/catalog.html",
        {
            "varieties": varieties,
            "crops": crops,
            "crop_code": crop_code,
            "difficulty": difficulty,
            "difficulties": Crop.Difficulty.choices,
            "q": q,
        },
    )


def public_variety(request: HttpRequest, slug: str) -> HttpResponse:
    variety = get_object_or_404(Variety.objects.select_related("crop"), slug=slug)
    notes = SeedReturn.objects.filter(variety=variety).exclude(grower_notes="").order_by("-submitted_at")[:6]
    return render(
        request,
        "public/variety.html",
        {"variety": variety, "crop": variety.crop, "lots": variety.available_lots, "notes": notes},
    )


def lot_public(request: HttpRequest, code: str) -> HttpResponse:
    """The page a packet's QR code opens on a borrower's phone."""
    lot = get_object_or_404(SeedLot.objects.select_related("variety__crop"), code__iexact=code)
    notes = (
        SeedReturn.objects.filter(variety=lot.variety).exclude(grower_notes="").order_by("-submitted_at")[:3]
    )
    return render(
        request,
        "public/lot.html",
        {"lot": lot, "variety": lot.variety, "crop": lot.crop, "lineage": lot.lineage(), "notes": notes},
    )


# -- staff: varieties -----------------------------------------------------------


@login_required
def variety_list(request: HttpRequest) -> HttpResponse:
    varieties = (
        Variety.objects.with_stock()
        .select_related("crop")
        .annotate(lot_count=Count("lots", distinct=True))
        .order_by("crop__name", "name")
    )
    crop_code = request.GET.get("crop", "")
    stock = request.GET.get("stock", "")
    q = request.GET.get("q", "").strip()
    if crop_code:
        varieties = varieties.filter(crop__code=crop_code)
    if q:
        varieties = varieties.filter(Q(name__icontains=q) | Q(crop__name__icontains=q))
    if stock == "in":
        varieties = varieties.filter(packets_available__gt=0)
    elif stock == "out":
        varieties = varieties.filter(packets_available=0)
    page = Paginator(varieties, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "catalog/variety_list.html",
        {
            "page_obj": page,
            "varieties": page.object_list,
            "crops": Crop.objects.all(),
            "crop_code": crop_code,
            "stock": stock,
            "q": q,
        },
    )


@login_required
def variety_detail(request: HttpRequest, slug: str) -> HttpResponse:
    variety = get_object_or_404(Variety.objects.select_related("crop"), slug=slug)
    lots = variety.lots.order_by("-harvest_year", "code")
    loans = Loan.objects.filter(lot__variety=variety)
    returns = SeedReturn.objects.filter(variety=variety).select_related("borrower")
    return render(
        request,
        "catalog/variety_detail.html",
        {
            "variety": variety,
            "crop": variety.crop,
            "lots": lots,
            "packets_on_shelf": variety.packets_on_shelf,
            "loan_total": loans.aggregate(total=Sum("packets"))["total"] or 0,
            "loans_out": loans.filter(status=Loan.Status.OUT).count(),
            "returns": returns[:10],
            "return_count": returns.filter(outcome=SeedReturn.Outcome.SEED).count(),
        },
    )


class VarietyCreateView(LoginRequiredMixin, CreateView):
    model = Variety
    form_class = VarietyForm
    template_name = "catalog/variety_form.html"

    def form_valid(self, form):
        messages.success(self.request, f"Added {form.instance.name}.")
        return super().form_valid(form)


class VarietyUpdateView(LoginRequiredMixin, UpdateView):
    model = Variety
    form_class = VarietyForm
    template_name = "catalog/variety_form.html"

    def form_valid(self, form):
        messages.success(self.request, "Saved.")
        return super().form_valid(form)


# -- staff: lots -------------------------------------------------------------------

LOT_FLAGS = {
    "reprint": "Labels to print",
    "testing": "Awaiting germination test",
    "retest": "Due for a retest",
    "crossed": "May be crossed",
}


@login_required
def lot_list(request: HttpRequest) -> HttpResponse:
    lots = SeedLot.objects.select_related("variety__crop", "parent")
    status = request.GET.get("status", "")
    crop_code = request.GET.get("crop", "")
    flag = request.GET.get("flag", "")
    q = request.GET.get("q", "").strip()
    if status in SeedLot.Status.values:
        lots = lots.filter(status=status)
    if crop_code:
        lots = lots.filter(variety__crop__code=crop_code)
    if q:
        lots = lots.filter(Q(code__icontains=q) | Q(variety__name__icontains=q) | Q(source_name__icontains=q))
    if flag == "reprint":
        lots = lots.filter(labels_need_reprint=True, status=SeedLot.Status.AVAILABLE)
    elif flag == "testing":
        lots = lots.filter(status=SeedLot.Status.TESTING)
    elif flag == "crossed":
        lots = lots.filter(may_be_crossed=True)
    elif flag == "retest":
        lots = [lot for lot in lots.filter(status=SeedLot.Status.AVAILABLE) if lot.retest_due]
    page = Paginator(lots, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "catalog/lot_list.html",
        {
            "page_obj": page,
            "lots": page.object_list,
            "crops": Crop.objects.all(),
            "statuses": SeedLot.Status.choices,
            "flags": LOT_FLAGS,
            "status": status,
            "crop_code": crop_code,
            "flag": flag,
            "q": q,
        },
    )


@login_required
def lot_detail(request: HttpRequest, code: str) -> HttpResponse:
    lot = get_object_or_404(SeedLot.objects.select_related("variety__crop", "parent"), code=code)
    if request.method == "POST" and request.POST.get("action") == "reprint":
        lot.labels_need_reprint = True
        lot.save(update_fields=["labels_need_reprint", "updated_at"])
        messages.success(request, f"{lot.code} added to the label print queue.")
        return redirect(lot)
    return render(
        request,
        "catalog/lot_detail.html",
        {
            "lot": lot,
            "variety": lot.variety,
            "crop": lot.crop,
            "lineage": lot.lineage(),
            "children": lot.children.select_related("variety"),
            "tests": lot.germination_tests.prefetch_related("counts"),
            "running_test": lot.germination_tests.filter(status="running").first(),
            "loans": lot.loans.select_related("checkout__borrower")[:20],
            "loan_total": lot.loans.aggregate(total=Sum("packets"))["total"] or 0,
            "origin_return": SeedReturn.objects.filter(resulting_lot=lot).first(),
            "qr_url": f"{public_base_url(request)}{lot.get_public_url()}",
        },
    )


class LotCreateView(LoginRequiredMixin, CreateView):
    model = SeedLot
    form_class = SeedLotCreateForm
    template_name = "catalog/lot_form.html"

    def get_initial(self):
        initial = super().get_initial()
        variety_slug = self.request.GET.get("variety")
        if variety_slug:
            variety = Variety.objects.filter(slug=variety_slug).first()
            if variety:
                initial["variety"] = variety
        return initial

    def form_valid(self, form):
        response = super().form_valid(form)
        lot = self.object
        messages.success(self.request, f"Lot {lot.code} created. Its labels are in the print queue.")
        if form.cleaned_data.get("start_test"):
            return redirect(reverse("germination:test_start", args=[lot.code]))
        return response


class LotUpdateView(LoginRequiredMixin, UpdateView):
    model = SeedLot
    form_class = SeedLotUpdateForm
    template_name = "catalog/lot_form.html"
    slug_field = "code"
    slug_url_kwarg = "code"

    def form_valid(self, form):
        messages.success(self.request, "Saved.")
        return super().form_valid(form)


@login_required
def crop_list(request: HttpRequest) -> HttpResponse:
    crops = Crop.objects.annotate(variety_count=Count("varieties")).order_by("name")
    return render(request, "catalog/crop_list.html", {"crops": crops})
