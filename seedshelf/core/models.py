"""Library-wide settings, editable by staff in the admin."""

from __future__ import annotations

import calendar
import datetime as dt

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

MONTH_CHOICES = [(number, calendar.month_name[number]) for number in range(1, 13)]


class LibraryProfile(models.Model):
    """A single row describing this seed library and its lending rules."""

    name = models.CharField(max_length=120, default="Community Seed Library")
    host_library = models.CharField(
        max_length=120,
        blank=True,
        help_text="The public library or organization that hosts the seed library.",
    )
    tagline = models.CharField(
        max_length=200,
        blank=True,
        default="Borrow seeds. Grow them out. Save some. Bring them back.",
    )
    about = models.TextField(blank=True, help_text="Shown on the public home page.")
    public_url = models.URLField(
        blank=True,
        help_text=(
            "Public address of this Seedshelf, printed in label QR codes "
            "(for example https://seeds.example-library.org). Leave blank to use "
            "the address labels are printed from."
        ),
    )
    contact_email = models.EmailField(blank=True)
    max_packets_per_visit = models.PositiveSmallIntegerField(
        default=5, validators=[MinValueValidator(1), MaxValueValidator(50)]
    )
    return_due_month = models.PositiveSmallIntegerField(
        default=11,
        choices=MONTH_CHOICES,
        help_text="Borrowers are asked to bring saved seed back by the end of this month.",
    )
    min_germination_rate = models.PositiveSmallIntegerField(
        default=60,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Lots that test below this percentage are taken off the shelf.",
    )
    retest_after_months = models.PositiveSmallIntegerField(
        default=12,
        validators=[MinValueValidator(1), MaxValueValidator(60)],
        help_text="Lots are flagged for a fresh germination test after this many months.",
    )
    low_stock_threshold = models.PositiveSmallIntegerField(
        default=3, help_text="Varieties with this many packets or fewer are flagged."
    )
    kiosk_allow_anonymous = models.BooleanField(
        default=True, help_text="Let borrowers check out at the kiosk without a library card."
    )
    kiosk_auto_register_cards = models.BooleanField(
        default=True,
        help_text="Create a borrower record the first time an unknown card is used at the kiosk.",
    )
    kiosk_idle_seconds = models.PositiveSmallIntegerField(
        default=90,
        validators=[MinValueValidator(20), MaxValueValidator(900)],
        help_text="The kiosk returns to its welcome screen after this many idle seconds.",
    )
    label_footer = models.CharField(
        max_length=80, blank=True, default="Free to borrow · Please return saved seed"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "library profile"
        verbose_name_plural = "library profile"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs) -> None:
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get(cls) -> LibraryProfile:
        profile, _ = cls.objects.get_or_create(pk=1)
        return profile

    def due_date_for(self, borrowed_on: dt.date) -> dt.date:
        """Last day of the return month, in the season the seed was borrowed."""
        year = borrowed_on.year
        if borrowed_on.month > self.return_due_month:
            year += 1
        last_day = calendar.monthrange(year, self.return_due_month)[1]
        return dt.date(year, self.return_due_month, last_day)
