"""Template context shared by every page."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest
from django.utils.functional import SimpleLazyObject

from .version import build_info


def _nav_counts() -> dict[str, int]:
    from seedshelf.catalog.models import SeedLot
    from seedshelf.circulation.models import SeedReturn
    from seedshelf.germination.services import due_tests

    return {
        "returns": SeedReturn.objects.filter(status=SeedReturn.Status.SUBMITTED).count(),
        "germination": len(due_tests()),
        "labels": SeedLot.objects.filter(labels_need_reprint=True, status=SeedLot.Status.AVAILABLE).count(),
    }


def seedshelf(request: HttpRequest) -> dict:
    from seedshelf.core.models import LibraryProfile

    context = {
        "library": SimpleLazyObject(LibraryProfile.get),
        "build": build_info(),
        "public_demo": settings.SEEDSHELF_PUBLIC_DEMO,
    }
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        context["nav_counts"] = SimpleLazyObject(_nav_counts)
    return context
