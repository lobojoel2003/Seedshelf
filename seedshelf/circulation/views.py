"""Staff screens for loans, borrowers and the guided return form."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView

from seedshelf.catalog.models import Variety

from . import services
from .forms import BorrowerForm, DeskCheckoutForm, IntakeForm, ReturnForm, ReturnStartForm
from .grading import SUMMARIES
from .models import Borrower, Channel, Checkout, Loan, SeedReturn
from .questions import clean_answers, describe_answers, questions_for

LOAN_FILTERS = {
    "out": "Out growing",
    "overdue": "Past due",
    "returned": "Seed returned",
    "reported": "Grow reports",
    "closed": "Closed",
    "all": "All",
}


def _safe_next(request: HttpRequest, fallback: str) -> str:
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return target
    return fallback


# -- loans & checkouts ---------------------------------------------------------------


@login_required
def loan_list(request: HttpRequest) -> HttpResponse:
    status = request.GET.get("status", "out")
    if status not in LOAN_FILTERS:
        status = "out"
    loans = Loan.objects.select_related("lot__variety__crop", "checkout__borrower")
    if status == "overdue":
        loans = loans.filter(status=Loan.Status.OUT, due_on__lt=timezone.localdate())
    elif status != "all":
        loans = loans.filter(status=status)
    season = request.GET.get("season", "")
    if season.isdigit():
        loans = loans.filter(checkout__season=int(season))
    q = request.GET.get("q", "").strip()
    if q:
        loans = loans.filter(
            Q(checkout__code__icontains=q)
            | Q(lot__variety__name__icontains=q)
            | Q(lot__code__icontains=q)
            | Q(checkout__borrower__card_number=q)
            | Q(checkout__borrower__first_name__icontains=q)
        )
    page = Paginator(loans, 50).get_page(request.GET.get("page"))
    seasons = Checkout.objects.values_list("season", flat=True).distinct().order_by("-season")
    return render(
        request,
        "circulation/loan_list.html",
        {
            "page_obj": page,
            "loans": page.object_list,
            "filters": LOAN_FILTERS,
            "status": status,
            "season": season,
            "seasons": seasons,
            "q": q,
        },
    )


@login_required
@require_POST
def loan_close(request: HttpRequest, pk: int) -> HttpResponse:
    loan = get_object_or_404(Loan, pk=pk)
    services.close_loan(loan)
    messages.success(request, f"Closed the loan of {loan.lot.variety.name}.")
    return redirect(_safe_next(request, reverse("circulation:loan_list")))


@login_required
def checkout_detail(request: HttpRequest, code: str) -> HttpResponse:
    checkout = get_object_or_404(Checkout.objects.select_related("borrower", "created_by"), code=code)
    loans = checkout.loans.select_related("lot__variety__crop").prefetch_related("returns")
    return render(request, "circulation/checkout_detail.html", {"checkout": checkout, "loans": loans})


@login_required
def checkout_new(request: HttpRequest) -> HttpResponse:
    form = DeskCheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        borrower = None
        card = form.cleaned_data["card_number"].strip()
        if card:
            result = services.identify_card(card)
            if not result.ok:
                form.add_error("card_number", result.message)
            borrower = result.borrower
        if not form.errors:
            lines = [services.CheckoutLine(lot=lot, packets=n) for lot, n in form.cleaned_data["lot_codes"]]
            try:
                checkout = services.create_checkout(
                    lines,
                    borrower=borrower,
                    neighborhood=form.cleaned_data["neighborhood"],
                    channel=Channel.DESK,
                    user=request.user,
                    enforce_limit=False,
                )
            except services.LendingError as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, f"Checked out. Receipt code {checkout.code}.")
                return redirect(checkout)
    return render(request, "circulation/checkout_form.html", {"form": form})


# -- borrowers -------------------------------------------------------------------------


@login_required
def borrower_list(request: HttpRequest) -> HttpResponse:
    borrowers = Borrower.objects.annotate(
        visits=Count("checkouts", distinct=True),
        packets=Sum("checkouts__loans__packets"),
    ).order_by("-created_at")
    q = request.GET.get("q", "").strip()
    if q:
        borrowers = borrowers.filter(
            Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(card_number__icontains=q)
            | Q(email__icontains=q)
            | Q(neighborhood__icontains=q)
        )
    page = Paginator(borrowers, 50).get_page(request.GET.get("page"))
    return render(
        request, "circulation/borrower_list.html", {"page_obj": page, "borrowers": page.object_list, "q": q}
    )


@login_required
def borrower_detail(request: HttpRequest, pk: int) -> HttpResponse:
    borrower = get_object_or_404(Borrower, pk=pk)
    loans = Loan.objects.filter(checkout__borrower=borrower).select_related("lot__variety__crop", "checkout")
    returns = borrower.returns.select_related("variety__crop")
    return render(
        request,
        "circulation/borrower_detail.html",
        {"borrower": borrower, "loans": loans, "returns": returns},
    )


class BorrowerCreateView(LoginRequiredMixin, CreateView):
    model = Borrower
    form_class = BorrowerForm
    template_name = "circulation/borrower_form.html"


class BorrowerUpdateView(LoginRequiredMixin, UpdateView):
    model = Borrower
    form_class = BorrowerForm
    template_name = "circulation/borrower_form.html"


# -- returns ----------------------------------------------------------------------------

RETURN_TABS = {
    "submitted": "Awaiting intake",
    "accepted": "Accepted",
    "declined": "Declined",
    "reports": "Grow reports",
}


@login_required
def return_list(request: HttpRequest) -> HttpResponse:
    tab = request.GET.get("tab", "submitted")
    if tab not in RETURN_TABS:
        tab = "submitted"
    returns = SeedReturn.objects.select_related("variety__crop", "borrower", "resulting_lot")
    if tab == "reports":
        returns = returns.exclude(outcome=SeedReturn.Outcome.SEED)
    else:
        returns = returns.filter(status=tab, outcome=SeedReturn.Outcome.SEED)
    if tab == "submitted":
        returns = returns.order_by("submitted_at")
    page = Paginator(returns, 50).get_page(request.GET.get("page"))
    counts = {
        "submitted": SeedReturn.objects.filter(status="submitted").count(),
    }
    return render(
        request,
        "circulation/return_list.html",
        {"page_obj": page, "returns": page.object_list, "tabs": RETURN_TABS, "tab": tab, "counts": counts},
    )


@login_required
def return_start(request: HttpRequest) -> HttpResponse:
    form = ReturnStartForm(request.GET or None)
    loans = None
    if request.GET and form.is_valid():
        code = form.cleaned_data["code"]
        card = form.cleaned_data["card_number"]
        variety = form.cleaned_data["variety"]
        if code or card:
            loans = services.open_loans_for(code=code, card=card)
            if len(loans) == 1 and not variety:
                return redirect(f"{reverse('circulation:return_new')}?loan={loans[0].pk}")
            if not loans and not variety:
                messages.warning(request, "No open loans found. Choose the variety instead.")
        if variety and not loans:
            return redirect(f"{reverse('circulation:return_new')}?variety={variety.slug}")
    return render(request, "circulation/return_start.html", {"form": form, "loans": loans})


@login_required
def return_new(request: HttpRequest) -> HttpResponse:
    loan = None
    loan_id = request.GET.get("loan", "")
    if loan_id.isdigit():
        loan = get_object_or_404(
            Loan.objects.select_related("lot__variety__crop", "checkout__borrower"), pk=int(loan_id)
        )
        variety = loan.lot.variety
    else:
        variety = get_object_or_404(
            Variety.objects.select_related("crop"), slug=request.GET.get("variety", "")
        )
    crop = variety.crop
    questions = questions_for(crop)
    form = ReturnForm(request.POST or None, questions=questions)
    if request.method == "POST" and form.is_valid():
        outcome = form.cleaned_data["outcome"]
        answers = {}
        if outcome == SeedReturn.Outcome.SEED:
            cleaned = clean_answers(crop, form.raw_answers())
            for key, error in cleaned.errors.items():
                form.add_error(f"q_{key}", error)
            answers = cleaned.answers
        if not form.errors:
            seed_return = services.submit_return(
                variety=variety,
                loan=loan,
                outcome=outcome,
                harvest_year=form.cleaned_data["harvest_year"],
                answers=answers,
                amount=form.cleaned_data["amount"] or "",
                rating=form.cleaned_data["rating"],
                grower_notes=form.cleaned_data["grower_notes"],
                grown_in=form.cleaned_data["grown_in"],
                channel=Channel.DESK,
            )
            if seed_return.brought_seed:
                messages.success(request, f"Graded {seed_return.grade}. Finish intake below.")
            else:
                messages.success(request, "Thanks! The grow report is saved.")
            return redirect(seed_return)
    return render(
        request,
        "circulation/return_form.html",
        {"form": form, "variety": variety, "crop": crop, "loan": loan},
    )


@login_required
def return_detail(request: HttpRequest, code: str) -> HttpResponse:
    seed_return = get_object_or_404(
        SeedReturn.objects.select_related("variety__crop", "borrower", "loan__lot", "resulting_lot"),
        code=code,
    )
    intake_form = None
    if seed_return.status == SeedReturn.Status.SUBMITTED and seed_return.brought_seed:
        initial_grade = seed_return.grade if seed_return.grade in {"A", "B", "C"} else "C"
        intake_form = IntakeForm(
            request.POST if request.POST.get("action") == "accept" else None,
            initial={"grade": initial_grade, "may_be_crossed": seed_return.may_be_crossed},
        )
        if request.method == "POST":
            action = request.POST.get("action")
            if action == "decline":
                services.decline_return(seed_return, notes=request.POST.get("notes", ""), user=request.user)
                messages.info(request, f"Return {seed_return.code} declined.")
                return redirect(seed_return)
            if action == "accept" and intake_form.is_valid():
                data = intake_form.cleaned_data
                try:
                    lot = services.accept_return(
                        seed_return,
                        packets=data["packets"],
                        bulk_grams=data["bulk_grams"],
                        seeds_per_packet=data["seeds_per_packet"],
                        storage_location=data["storage_location"],
                        grade=data["grade"],
                        may_be_crossed=data["may_be_crossed"],
                        notes=data["notes"],
                        user=request.user,
                    )
                except services.LendingError as exc:
                    messages.error(request, str(exc))
                else:
                    messages.success(
                        request,
                        f"Accepted as lot {lot.code}. Start a germination test before it goes on the shelf.",
                    )
                    return redirect(seed_return)
    grade = seed_return.grade
    return render(
        request,
        "circulation/return_detail.html",
        {
            "seed_return": seed_return,
            "crop": seed_return.variety.crop,
            "answers": describe_answers(seed_return.variety.crop, seed_return.answers),
            "grade_title": SUMMARIES[grade][0] if grade else "",
            "grade_summary": SUMMARIES[grade][1] if grade else "",
            "intake_form": intake_form,
        },
    )
