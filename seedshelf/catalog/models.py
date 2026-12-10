"""What the seed library holds: crops, varieties and lots of seed."""

from __future__ import annotations

import datetime as dt
import math

from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import IntegrityError, models, transaction
from django.db.models import Q, Sum
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


def format_distance(meters: int) -> str:
    """Human-friendly metric + imperial distance, e.g. ``800 m (½ mile)``."""
    if meters <= 0:
        return "no isolation needed"
    feet = meters * 3.28084
    miles = meters / 1609.344
    if miles >= 0.9:
        rounded = round(miles * 2) / 2
        mile_text = f"{rounded:g} mile" + ("" if rounded == 1 else "s")
        km = meters / 1000
        return f"{km:g} km ({mile_text})"
    if miles >= 0.4:
        return f"{meters:,} m (½ mile)"
    step = 5 if feet < 100 else 50
    return f"{meters:,} m ({round(feet / step) * step:,.0f} ft)"


class Crop(models.Model):
    """A crop at the level where cross-pollination happens (usually a species)."""

    class Pollination(models.TextChoices):
        SELF = "self", "Self-pollinating"
        INSECT = "insect", "Insect-pollinated"
        WIND = "wind", "Wind-pollinated"

    class LifeCycle(models.TextChoices):
        ANNUAL = "annual", "Annual"
        BIENNIAL = "biennial", "Biennial (seed in year two)"

    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    name = models.CharField(max_length=80, unique=True)
    botanical_name = models.CharField(max_length=120)
    family = models.CharField(max_length=80)
    code = models.CharField(
        max_length=4,
        unique=True,
        validators=[RegexValidator(r"^[A-Z]{2,4}$", "Use 2–4 capital letters.")],
        help_text="Short prefix used in lot codes, e.g. TOM for tomato.",
    )
    emoji = models.CharField(max_length=8, blank=True)
    pollination = models.CharField(max_length=10, choices=Pollination.choices)
    life_cycle = models.CharField(max_length=10, choices=LifeCycle.choices, default=LifeCycle.ANNUAL)
    difficulty = models.CharField(max_length=12, choices=Difficulty.choices)
    cross_group = models.CharField(
        max_length=160,
        help_text="What this crop crosses with, e.g. “other C. pepo squash (zucchini, acorn)”.",
    )
    isolation_distance_m = models.PositiveIntegerField(
        help_text="Recommended distance from other varieties of the same crop, in meters."
    )
    min_plants = models.PositiveSmallIntegerField(
        default=6, help_text="Fewest plants to save from to keep the variety healthy."
    )
    viability_years = models.PositiveSmallIntegerField(
        default=3, help_text="Typical storage life of the seed in years."
    )
    germ_days_min = models.PositiveSmallIntegerField(default=5)
    germ_days_max = models.PositiveSmallIntegerField(default=10)
    germ_temp_c_min = models.PositiveSmallIntegerField(default=20)
    germ_temp_c_max = models.PositiveSmallIntegerField(default=27)
    seed_saving_tips = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    @property
    def isolation_display(self) -> str:
        return format_distance(self.isolation_distance_m)

    @property
    def germ_temp_display(self) -> str:
        lo_f = round(self.germ_temp_c_min * 9 / 5 + 32)
        hi_f = round(self.germ_temp_c_max * 9 / 5 + 32)
        return f"{self.germ_temp_c_min}–{self.germ_temp_c_max} °C ({lo_f}–{hi_f} °F)"

    @property
    def short_name(self) -> str:
        """Name without a trailing botanical qualifier: 'Winter squash (C. maxima)' → 'Winter squash'."""
        return self.name.split(" (")[0]


class VarietyQuerySet(models.QuerySet):
    def with_stock(self) -> VarietyQuerySet:
        available = Q(lots__status=SeedLot.Status.AVAILABLE)
        return self.annotate(
            packets_available=models.functions.Coalesce(Sum("lots__packets_on_hand", filter=available), 0)
        )

    def in_stock(self) -> VarietyQuerySet:
        return self.with_stock().filter(packets_available__gt=0)


class Variety(models.Model):
    crop = models.ForeignKey(Crop, on_delete=models.PROTECT, related_name="varieties")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    days_to_maturity = models.PositiveSmallIntegerField(null=True, blank=True)
    is_heirloom = models.BooleanField("heirloom", default=False)
    is_hybrid = models.BooleanField(
        "hybrid (F1)",
        default=False,
        help_text="Seed saved from hybrids will not come true to type.",
    )
    is_local = models.BooleanField(
        "locally adapted", default=False, help_text="Grown out locally for several seasons."
    )
    origin = models.TextField(blank=True, help_text="Where the variety comes from; its story.")
    growing_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = VarietyQuerySet.as_manager()

    class Meta:
        ordering = ["crop__name", "name"]
        verbose_name_plural = "varieties"
        constraints = [models.UniqueConstraint(fields=["crop", "name"], name="unique_variety_per_crop")]

    def __str__(self) -> str:
        return f"{self.name} ({self.crop.short_name})"

    def save(self, *args, **kwargs) -> None:
        if not self.slug:
            base = slugify(f"{self.name}-{self.crop.short_name}")[:120] or "variety"
            slug, n = base, 2
            while Variety.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("catalog:variety_detail", args=[self.slug])

    def get_public_url(self) -> str:
        return reverse("catalog:public_variety", args=[self.slug])

    @property
    def available_lots(self) -> models.QuerySet[SeedLot]:
        return self.lots.filter(status=SeedLot.Status.AVAILABLE, packets_on_hand__gt=0).order_by(
            "harvest_year", "received_on", "pk"
        )

    @property
    def packets_on_shelf(self) -> int:
        return self.available_lots.aggregate(total=Sum("packets_on_hand"))["total"] or 0

    def next_lot_for_checkout(self) -> SeedLot | None:
        """Oldest available lot first, so older seed is used while it is still viable."""
        return self.available_lots.first()


class SeedLot(models.Model):
    """A batch of seed of one variety, from one source and one harvest."""

    class Source(models.TextChoices):
        DONATION = "donation", "Donation"
        COMMERCIAL = "commercial", "Seed company"
        RETURN = "return", "Borrower return"
        GROWOUT = "growout", "Library grow-out"
        SWAP = "swap", "Seed swap"

    class Status(models.TextChoices):
        TESTING = "testing", "Awaiting germination test"
        AVAILABLE = "available", "On the shelf"
        RETIRED = "retired", "Retired"

    class Grade(models.TextChoices):
        A = "A", "A · Library grade"
        B = "B", "B · Good"
        C = "C", "C · Grower's choice"

    variety = models.ForeignKey(Variety, on_delete=models.PROTECT, related_name="lots")
    code = models.CharField(max_length=24, unique=True, editable=False)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="children",
        help_text="The lot this seed was grown from.",
    )
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.DONATION)
    source_name = models.CharField(
        max_length=120,
        blank=True,
        help_text="Seed company or donor. Shown publicly; leave borrowers' names out.",
    )
    harvest_year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1950), MaxValueValidator(2100)]
    )
    grown_in = models.CharField(
        max_length=120, blank=True, help_text="Town or neighborhood where it was grown."
    )
    received_on = models.DateField(default=timezone.localdate)
    packets_on_hand = models.PositiveIntegerField(default=0)
    seeds_per_packet = models.PositiveSmallIntegerField(null=True, blank=True)
    bulk_grams = models.DecimalField(
        "bulk seed (g)",
        max_digits=8,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Seed not yet packeted.",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.TESTING)
    grade = models.CharField(max_length=1, choices=Grade.choices, blank=True)
    may_be_crossed = models.BooleanField(
        default=False, help_text="Printed on the label so growers know what to expect."
    )
    germination_rate = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    germination_tested_on = models.DateField(null=True, blank=True)
    labels_need_reprint = models.BooleanField(default=True)
    storage_location = models.CharField(max_length=60, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["variety__crop__name", "variety__name", "-harvest_year", "code"]

    def __str__(self) -> str:
        return f"{self.code} · {self.variety.name}"

    def save(self, *args, **kwargs) -> None:
        if self.code:
            super().save(*args, **kwargs)
            return
        for _attempt in range(5):
            self.code = self._next_code()
            try:
                with transaction.atomic():
                    super().save(*args, **kwargs)
                return
            except IntegrityError:
                if SeedLot.objects.filter(code=self.code).exists():
                    self.pk = None
                    continue
                raise
        raise IntegrityError("Could not allocate a unique lot code.")

    def get_absolute_url(self) -> str:
        return reverse("catalog:lot_detail", args=[self.code])

    def _next_code(self) -> str:
        prefix = f"{self.variety.crop.code}-{self.harvest_year % 100:02d}-"
        existing = SeedLot.objects.filter(code__startswith=prefix).values_list("code", flat=True)
        numbers = [int(code.rsplit("-", 1)[1]) for code in existing if code.rsplit("-", 1)[1].isdigit()]
        return f"{prefix}{(max(numbers) if numbers else 0) + 1:03d}"

    def get_public_url(self) -> str:
        return reverse("catalog:lot_public", args=[self.code])

    # -- derived facts ----------------------------------------------------

    @property
    def crop(self) -> Crop:
        return self.variety.crop

    @property
    def age_years(self) -> int:
        return max(0, timezone.localdate().year - self.harvest_year)

    @property
    def viable_until(self) -> int:
        return self.harvest_year + self.crop.viability_years

    @property
    def past_viability(self) -> bool:
        return timezone.localdate().year > self.viable_until

    @property
    def retest_due(self) -> bool:
        if self.status == self.Status.RETIRED:
            return False
        if self.germination_tested_on is None:
            return True
        from seedshelf.core.models import LibraryProfile

        months = LibraryProfile.get().retest_after_months
        return timezone.localdate() - self.germination_tested_on > dt.timedelta(days=months * 30)

    @property
    def generation(self) -> int:
        """1 for seed that came from outside, +1 for every local grow-out."""
        depth, lot, seen = 1, self, {self.pk}
        while lot.parent_id and lot.parent_id not in seen:
            seen.add(lot.parent_id)
            lot = lot.parent
            depth += 1
        return depth

    def lineage(self) -> list[SeedLot]:
        """Ancestors, oldest first, ending with this lot."""
        chain, lot, seen = [self], self, {self.pk}
        while lot.parent_id and lot.parent_id not in seen:
            seen.add(lot.parent_id)
            lot = lot.parent
            chain.append(lot)
        return list(reversed(chain))

    @property
    def germination_display(self) -> str:
        return "Not yet tested" if self.germination_rate is None else f"{self.germination_rate}%"

    @property
    def is_lendable(self) -> bool:
        return self.status == self.Status.AVAILABLE and self.packets_on_hand > 0

    @property
    def source_display(self) -> str:
        if self.source_name:
            return self.source_name
        return self.get_source_display()

    def estimated_seeds_needed(self, plants_wanted: int = 1) -> int | None:
        """How many seeds to sow for ``plants_wanted`` plants at this lot's germination rate."""
        if not self.germination_rate:
            return None
        return math.ceil(plants_wanted / (self.germination_rate / 100))
