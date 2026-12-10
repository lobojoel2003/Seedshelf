"""What goes on a packet label."""

from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings
from django.http import HttpRequest

from seedshelf.catalog.models import SeedLot
from seedshelf.core.models import LibraryProfile


@dataclass(frozen=True)
class LabelContent:
    code: str
    variety: str
    crop: str
    botanical: str
    harvest: str
    source: str
    germination: str
    grown_in: str
    may_be_crossed: bool
    grade: str
    library: str
    footer: str
    qr_url: str

    @property
    def detail_line(self) -> str:
        if self.grown_in:
            return f"Harvest {self.harvest} · grown in {self.grown_in}"
        return f"Harvest {self.harvest} · {self.source}"


def public_base_url(request: HttpRequest | None = None) -> str:
    """Where QR codes should point: profile URL, then setting, then this request's host."""
    profile_url = LibraryProfile.get().public_url
    if profile_url:
        return profile_url.rstrip("/")
    if settings.SEEDSHELF_PUBLIC_URL:
        return settings.SEEDSHELF_PUBLIC_URL
    if request is not None:
        return request.build_absolute_uri("/").rstrip("/")
    return ""


def label_for(lot: SeedLot, base_url: str, profile: LibraryProfile | None = None) -> LabelContent:
    profile = profile or LibraryProfile.get()
    crop = lot.variety.crop
    if lot.germination_rate is None:
        germination = "Germination: not yet tested"
    else:
        tested = lot.germination_tested_on.strftime("%b %Y") if lot.germination_tested_on else ""
        germination = (
            f"Germination {lot.germination_rate}% ({tested})"
            if tested
            else (f"Germination {lot.germination_rate}%")
        )
    return LabelContent(
        code=lot.code,
        variety=lot.variety.name,
        crop=crop.short_name,
        botanical=crop.botanical_name,
        harvest=str(lot.harvest_year),
        source=lot.source_display,
        germination=germination,
        grown_in=lot.grown_in if lot.source == SeedLot.Source.RETURN else "",
        may_be_crossed=lot.may_be_crossed,
        grade=lot.grade,
        library=profile.name,
        footer=profile.label_footer,
        qr_url=f"{base_url}{lot.get_public_url()}",
    )
