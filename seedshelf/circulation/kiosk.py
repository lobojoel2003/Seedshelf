"""The self-service kiosk: a touch-friendly progressive web app and its JSON API.

Kiosk pages only work on devices a signed-in volunteer has enrolled (a signed,
long-lived cookie), so a public terminal can lend seed without exposing any
staff screens, and the API isn't open to the whole internet.
"""

from __future__ import annotations

import datetime as dt
import functools
import json
import uuid
from collections.abc import Callable

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from seedshelf.catalog.models import SeedLot, Variety
from seedshelf.core.models import LibraryProfile
from seedshelf.version import build_info

from . import services
from .grading import SUMMARIES
from .models import Channel, Loan, SeedReturn
from .questions import clean_answers, questions_for

COOKIE_NAME = "seedshelf_kiosk"
COOKIE_SALT = "seedshelf.kiosk.enrollment"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365 * 5


def enrolled_kiosk_name(request: HttpRequest) -> str | None:
    try:
        value = request.get_signed_cookie(COOKIE_NAME, salt=COOKIE_SALT, max_age=COOKIE_MAX_AGE)
    except (KeyError, signing.BadSignature):
        return None
    return value or None


def kiosk_allowed(request: HttpRequest) -> bool:
    if not settings.SEEDSHELF_KIOSK_REQUIRE_ENROLLMENT:
        return True
    return request.user.is_authenticated or enrolled_kiosk_name(request) is not None


def kiosk_required(view: Callable) -> Callable:
    @functools.wraps(view)
    def wrapper(request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if kiosk_allowed(request):
            return view(request, *args, **kwargs)
        if "/api/" in request.path:
            return JsonResponse(
                {"ok": False, "message": "This device isn't enrolled as a kiosk."}, status=403
            )
        return render(request, "kiosk/not_enrolled.html", status=403)

    return wrapper


def long_date(value: dt.date) -> str:
    return f"{value:%B} {value.day}, {value.year}"


def _json_body(request: HttpRequest) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _uuid(value) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        return None


def _error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"ok": False, "message": message}, status=status)


# -- pages ------------------------------------------------------------------------


@never_cache
@ensure_csrf_cookie
@kiosk_required
def app(request: HttpRequest) -> HttpResponse:
    profile = LibraryProfile.get()
    config = {
        "library": profile.name,
        "maxPackets": profile.max_packets_per_visit,
        "idleSeconds": profile.kiosk_idle_seconds,
        "allowAnonymous": profile.kiosk_allow_anonymous,
        "returnBy": long_date(profile.due_date_for(timezone.localdate())),
        "version": build_info().version,
        "staff": request.user.is_authenticated,
        "urls": {
            "catalog": reverse("kiosk:api_catalog"),
            "identify": reverse("kiosk:api_identify"),
            "checkout": reverse("kiosk:api_checkout"),
            "loans": reverse("kiosk:api_loans"),
            "questions": reverse("kiosk:api_questions", args=[0]).replace("/0/", "/{id}/"),
            "return": reverse("kiosk:api_return"),
            "sw": reverse("kiosk:service_worker"),
            "home": reverse("kiosk:app"),
        },
    }
    return render(
        request,
        "kiosk/app.html",
        {"config": config, "kiosk_name": enrolled_kiosk_name(request)},
    )


@login_required
def enroll(request: HttpRequest) -> HttpResponse:
    current = enrolled_kiosk_name(request)
    if request.method == "POST":
        action = request.POST.get("action", "enroll")
        response = redirect("kiosk:enroll")
        if action == "unenroll":
            response.delete_cookie(COOKIE_NAME)
            messages.info(request, "This device is no longer a kiosk.")
            return response
        name = (request.POST.get("name") or "Kiosk").strip()[:40] or "Kiosk"
        response = redirect("kiosk:app")
        response.set_signed_cookie(
            COOKIE_NAME,
            name,
            salt=COOKIE_SALT,
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            secure=settings.SESSION_COOKIE_SECURE,
            samesite="Lax",
        )
        return response
    return render(request, "kiosk/enroll.html", {"current": current})


@require_GET
def manifest(request: HttpRequest) -> JsonResponse:
    profile = LibraryProfile.get()
    data = {
        "name": f"{profile.name} kiosk",
        "short_name": "Seed kiosk",
        "description": "Borrow and return seeds.",
        "id": reverse("kiosk:app"),
        "start_url": reverse("kiosk:app"),
        "scope": reverse("kiosk:app"),
        "display": "fullscreen",
        "display_override": ["fullscreen", "standalone"],
        "orientation": "any",
        "background_color": "#fbf8f1",
        "theme_color": "#2f6b3f",
        "icons": [
            {"src": static("seedshelf/img/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("seedshelf/img/icon-512.png"), "sizes": "512x512", "type": "image/png"},
            {
                "src": static("seedshelf/img/icon-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }
    response = JsonResponse(data)
    response["Content-Type"] = "application/manifest+json"
    return response


@require_GET
def service_worker(request: HttpRequest) -> HttpResponse:
    assets = [
        reverse("kiosk:app"),
        static("seedshelf/css/kiosk.css"),
        static("seedshelf/js/kiosk.js"),
        static("seedshelf/img/logo.svg"),
        static("seedshelf/img/icon-192.png"),
    ]
    context = {
        "cache_version": f"{build_info().version}-{build_info().build}",
        "assets_json": json.dumps(assets),
        "catalog_url": reverse("kiosk:api_catalog"),
    }
    response = render(request, "kiosk/sw.js", context, content_type="application/javascript")
    response["Cache-Control"] = "no-cache"
    response["Service-Worker-Allowed"] = reverse("kiosk:app")
    return response


# -- API ---------------------------------------------------------------------------


@require_GET
@kiosk_required
def api_catalog(request: HttpRequest) -> JsonResponse:
    varieties = Variety.objects.with_stock().select_related("crop").order_by("crop__name", "name")
    lots_by_variety: dict[int, list[str]] = {}
    for variety_id, code in SeedLot.objects.filter(
        status=SeedLot.Status.AVAILABLE, packets_on_hand__gt=0
    ).values_list("variety_id", "code"):
        lots_by_variety.setdefault(variety_id, []).append(code)
    items, crops = [], {}
    for variety in varieties:
        crop = variety.crop
        crops.setdefault(
            crop.code, {"code": crop.code, "name": crop.short_name, "emoji": crop.emoji, "inStock": False}
        )
        if variety.packets_available > 0:
            crops[crop.code]["inStock"] = True
        items.append(
            {
                "id": variety.pk,
                "name": variety.name,
                "crop": crop.short_name,
                "cropCode": crop.code,
                "emoji": crop.emoji,
                "difficulty": crop.difficulty,
                "difficultyLabel": crop.get_difficulty_display(),
                "packets": variety.packets_available,
                "heirloom": variety.is_heirloom,
                "local": variety.is_local,
                "days": variety.days_to_maturity,
                "description": variety.description[:220],
                "lots": lots_by_variety.get(variety.pk, []),
            }
        )
    return JsonResponse(
        {"varieties": items, "crops": list(crops.values()), "generated": timezone.now().isoformat()}
    )


@require_POST
@kiosk_required
def api_identify(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    result = services.identify_card(str(data.get("card", "")))
    if not result.ok:
        return _error(result.message)
    borrower = result.borrower
    return JsonResponse({"ok": True, "name": borrower.first_name if borrower else ""})


@require_POST
@kiosk_required
def api_checkout(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    profile = LibraryProfile.get()
    borrower = None
    card = str(data.get("card") or "").strip()
    if card:
        result = services.identify_card(card)
        if not result.ok:
            return _error(result.message)
        borrower = result.borrower
    elif not profile.kiosk_allow_anonymous and not request.user.is_authenticated:
        return _error("Please use your library card to borrow seeds.")

    raw_items = data.get("items") if isinstance(data.get("items"), list) else []
    lines: list[services.CheckoutLine] = []
    for item in raw_items[:50]:
        if not isinstance(item, dict):
            continue
        try:
            packets = max(1, min(20, int(item.get("packets", 1))))
        except (TypeError, ValueError):
            packets = 1
        lot_code = str(item.get("lot") or "").strip().upper()
        if lot_code:
            lot = SeedLot.objects.select_related("variety").filter(code=lot_code).first()
            if lot is None:
                return _error(f"We couldn't find packet {lot_code}.")
            lines.append(services.CheckoutLine(lot=lot, packets=packets))
            continue
        variety = (
            Variety.objects.filter(pk=item.get("variety")).first()
            if str(item.get("variety", "")).isdigit()
            else None
        )
        if variety is None:
            return _error("We couldn't find one of those seeds. Please try again.")
        lines.append(services.CheckoutLine(variety=variety, packets=packets))

    try:
        checkout = services.create_checkout(
            lines,
            borrower=borrower,
            neighborhood=str(data.get("neighborhood") or ""),
            channel=Channel.KIOSK,
            client_ref=_uuid(data.get("clientRef")),
            code=str(data.get("code") or ""),
            user=request.user,
            enforce_limit=not request.user.is_authenticated,
        )
    except services.LendingError as exc:
        return _error(str(exc))

    loans = checkout.loans.select_related("lot__variety__crop")
    return JsonResponse(
        {
            "ok": True,
            "code": checkout.code,
            "name": borrower.first_name if borrower else "",
            "due": long_date(loans[0].due_on) if loans else "",
            "items": [
                {
                    "variety": loan.lot.variety.name,
                    "crop": loan.lot.crop.short_name,
                    "emoji": loan.lot.crop.emoji,
                    "lot": loan.lot.code,
                    "packets": loan.packets,
                    "difficulty": loan.lot.crop.get_difficulty_display(),
                    "isolation": loan.lot.crop.isolation_display,
                    "pollination": loan.lot.crop.get_pollination_display(),
                }
                for loan in loans
            ],
        }
    )


@require_POST
@kiosk_required
def api_loans(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    loans = services.open_loans_for(code=str(data.get("code") or ""), card=str(data.get("card") or ""))
    return JsonResponse(
        {
            "ok": True,
            "loans": [
                {
                    "id": loan.pk,
                    "variety": loan.lot.variety_id,
                    "name": loan.lot.variety.name,
                    "crop": loan.lot.crop.short_name,
                    "emoji": loan.lot.crop.emoji,
                    "borrowed": loan.checkout.created_at.strftime("%B %Y"),
                }
                for loan in loans
            ],
        }
    )


@require_GET
@kiosk_required
def api_questions(request: HttpRequest, variety_id: int) -> JsonResponse:
    variety = Variety.objects.select_related("crop").filter(pk=variety_id).first()
    if variety is None:
        return _error("Unknown variety.", status=404)
    crop = variety.crop
    return JsonResponse(
        {
            "ok": True,
            "variety": {"id": variety.pk, "name": variety.name, "crop": crop.short_name, "emoji": crop.emoji},
            "questions": [question.as_dict() for question in questions_for(crop)],
            "outcomes": [{"value": v, "label": label} for v, label in SeedReturn.Outcome.choices],
            "amounts": [{"value": v, "label": label} for v, label in SeedReturn.Amount.choices],
            "harvestYear": timezone.localdate().year,
        }
    )


@require_POST
@kiosk_required
def api_return(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    variety = (
        Variety.objects.select_related("crop").filter(pk=data.get("variety")).first()
        if str(data.get("variety", "")).isdigit()
        else None
    )
    if variety is None:
        return _error("Please choose which seed you're returning.")
    outcome = str(data.get("outcome") or "")
    if outcome not in SeedReturn.Outcome.values:
        return _error("Please tell us what you're bringing back.")

    loan = None
    loan_id = str(data.get("loan") or "")
    if loan_id.isdigit():
        loan = (
            Loan.objects.select_related("checkout__borrower", "lot")
            .filter(Q(pk=int(loan_id)), lot__variety=variety)
            .first()
        )

    answers: dict = {}
    amount = ""
    if outcome == SeedReturn.Outcome.SEED:
        raw_answers = data.get("answers") if isinstance(data.get("answers"), dict) else {}
        cleaned = clean_answers(variety.crop, raw_answers)
        if not cleaned.is_valid:
            return JsonResponse(
                {"ok": False, "message": "Please answer every question.", "errors": cleaned.errors},
                status=400,
            )
        answers = cleaned.answers
        amount = str(data.get("amount") or "")
        if amount not in SeedReturn.Amount.values:
            return _error("Roughly how much seed are you returning?")

    try:
        rating = int(data.get("rating")) if data.get("rating") not in (None, "") else None
    except (TypeError, ValueError):
        rating = None
    if rating is not None and not 1 <= rating <= 5:
        rating = None
    try:
        harvest_year = int(data.get("harvestYear") or timezone.localdate().year)
    except (TypeError, ValueError):
        harvest_year = timezone.localdate().year
    harvest_year = max(1950, min(timezone.localdate().year, harvest_year))

    borrower = None
    card = str(data.get("card") or "").strip()
    if card and loan is None:
        result = services.identify_card(card)
        borrower = result.borrower if result.ok else None

    seed_return = services.submit_return(
        variety=variety,
        loan=loan,
        borrower=borrower,
        outcome=outcome,
        harvest_year=harvest_year,
        answers=answers,
        amount=amount,
        rating=rating,
        grower_notes=str(data.get("notes") or "")[:2000],
        grown_in=str(data.get("grownIn") or ""),
        channel=Channel.KIOSK,
        client_ref=_uuid(data.get("clientRef")),
        code=str(data.get("code") or ""),
    )
    title = SUMMARIES[seed_return.grade][0] if seed_return.grade else ""
    return JsonResponse(
        {
            "ok": True,
            "code": seed_return.code,
            "seed": seed_return.brought_seed,
            "grade": seed_return.grade,
            "gradeTitle": title,
            "mayBeCrossed": seed_return.may_be_crossed,
            "reasons": seed_return.grade_reasons,
        }
    )
