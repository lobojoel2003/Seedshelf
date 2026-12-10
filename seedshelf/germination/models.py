"""Germination tests: the 10-seed paper-towel test, recorded step by step."""

from __future__ import annotations

import datetime as dt

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from seedshelf.catalog.models import SeedLot


class GerminationTest(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "In progress"
        COMPLETE = "complete", "Complete"
        ABANDONED = "abandoned", "Abandoned"

    class Method(models.TextChoices):
        PAPER_TOWEL = "paper_towel", "Damp paper towel"
        SOIL = "soil", "Seed-starting mix"

    lot = models.ForeignKey(SeedLot, on_delete=models.CASCADE, related_name="germination_tests")
    method = models.CharField(max_length=12, choices=Method.choices, default=Method.PAPER_TOWEL)
    seeds_sown = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(1), MaxValueValidator(400)]
    )
    started_on = models.DateField(default=timezone.localdate)
    completed_on = models.DateField(null=True, blank=True)
    germinated = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    tested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_on", "-pk"]

    def __str__(self) -> str:
        return f"Germination test of {self.lot.code} ({self.started_on:%Y-%m-%d})"

    def get_absolute_url(self) -> str:
        return reverse("germination:test_detail", args=[self.pk])

    @property
    def rate(self) -> int | None:
        if self.germinated is None or not self.seeds_sown:
            return None
        return round(100 * self.germinated / self.seeds_sown)

    @property
    def first_check_on(self) -> dt.date:
        return self.started_on + dt.timedelta(days=self.lot.crop.germ_days_min)

    @property
    def final_check_on(self) -> dt.date:
        return self.started_on + dt.timedelta(days=self.lot.crop.germ_days_max)

    @property
    def day_number(self) -> int:
        end = self.completed_on or timezone.localdate()
        return (end - self.started_on).days

    @property
    def latest_count(self) -> int:
        latest = self.counts.order_by("-counted_on", "-pk").first()
        return latest.sprouted if latest else 0

    def check_schedule(self) -> list[dt.date]:
        """Suggested days to look at the towel: first expected sprouts, then every other day."""
        days = []
        current = self.first_check_on
        while current < self.final_check_on:
            days.append(current)
            current += dt.timedelta(days=2)
        days.append(self.final_check_on)
        return days

    @property
    def next_check_on(self) -> dt.date | None:
        """The first scheduled check after the most recent count."""
        if self.status != self.Status.RUNNING:
            return None
        last = self.counts.order_by("-counted_on").values_list("counted_on", flat=True).first()
        for day in self.check_schedule():
            if last is None or day > last:
                return day
        return None

    @property
    def is_due(self) -> bool:
        """True when a volunteer should look at the towel today."""
        if self.status != self.Status.RUNNING:
            return False
        next_check = self.next_check_on
        if next_check is None:
            return True  # every check is recorded; it only needs finishing
        return next_check <= timezone.localdate()

    @property
    def ready_to_finish(self) -> bool:
        return self.status == self.Status.RUNNING and timezone.localdate() >= self.final_check_on


class GerminationCount(models.Model):
    """A look at the towel: how many seeds have sprouted so far (cumulative)."""

    test = models.ForeignKey(GerminationTest, on_delete=models.CASCADE, related_name="counts")
    counted_on = models.DateField(default=timezone.localdate)
    sprouted = models.PositiveSmallIntegerField()
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["counted_on", "pk"]

    def __str__(self) -> str:
        return f"{self.counted_on}: {self.sprouted} sprouted"
