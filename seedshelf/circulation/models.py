"""Borrowers, checkouts and the seed (and stories) that come back."""

from __future__ import annotations

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import IntegrityError, models, transaction
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone

from seedshelf.catalog.models import SeedLot, Variety
from seedshelf.core import codes


class Channel(models.TextChoices):
    KIOSK = "kiosk", "Kiosk"
    DESK = "desk", "Staff desk"


def _save_with_unique_code(instance: models.Model, generate, *args, **kwargs) -> None:
    """Save ``instance``, regenerating ``instance.code`` on the rare collision."""
    model = type(instance)
    for _attempt in range(8):
        if not instance.code or model.objects.filter(code=instance.code).exclude(pk=instance.pk).exists():
            instance.code = generate()
        try:
            with transaction.atomic():
                models.Model.save(instance, *args, **kwargs)
            return
        except IntegrityError:
            if not model.objects.filter(code=instance.code).exclude(pk=instance.pk).exists():
                raise
            instance.code = ""
    raise IntegrityError(f"Could not allocate a unique {model.__name__} code.")


class Borrower(models.Model):
    card_number = models.CharField(max_length=32, unique=True, null=True, blank=True)
    first_name = models.CharField(max_length=60, blank=True)
    last_name = models.CharField(max_length=60, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    neighborhood = models.CharField(
        "neighborhood or ZIP", max_length=80, blank=True, help_text="Used for local reports."
    )
    koha_patron_id = models.CharField("Koha patron id", max_length=32, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["first_name", "last_name", "pk"]

    def __str__(self) -> str:
        return self.display_name

    def save(self, *args, **kwargs) -> None:
        self.card_number = (self.card_number or "").strip() or None
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("circulation:borrower_detail", args=[self.pk])

    @property
    def display_name(self) -> str:
        if self.first_name:
            initial = f" {self.last_name[:1]}." if self.last_name else ""
            return f"{self.first_name}{initial}"
        if self.card_number:
            return f"Card ···{self.card_number[-4:]}"
        return f"Borrower #{self.pk}"

    @property
    def masked_card(self) -> str:
        if not self.card_number:
            return "—"
        return f"···{self.card_number[-4:]}"


class Checkout(models.Model):
    """One visit: a borrower (or anonymous guest) taking one or more packets."""

    code = models.CharField(max_length=8, unique=True, editable=False)
    borrower = models.ForeignKey(
        Borrower, null=True, blank=True, on_delete=models.SET_NULL, related_name="checkouts"
    )
    neighborhood = models.CharField(max_length=80, blank=True)
    channel = models.CharField(max_length=8, choices=Channel.choices, default=Channel.KIOSK)
    client_ref = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    season = models.PositiveSmallIntegerField(db_index=True, editable=False)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.code

    def save(self, *args, **kwargs) -> None:
        if not self.season:
            self.season = timezone.localtime(self.created_at).year
        _save_with_unique_code(self, codes.checkout_code, *args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("circulation:checkout_detail", args=[self.code])

    @property
    def is_anonymous(self) -> bool:
        return self.borrower_id is None

    @property
    def borrower_display(self) -> str:
        if self.borrower_id:
            return self.borrower.display_name
        return f"Anonymous ({self.neighborhood})" if self.neighborhood else "Anonymous"

    @property
    def packets(self) -> int:
        return self.loans.aggregate(total=Sum("packets"))["total"] or 0


class Loan(models.Model):
    class Status(models.TextChoices):
        OUT = "out", "Out growing"
        RETURNED = "returned", "Seed returned"
        REPORTED = "reported", "Grew it, no seed back"
        CLOSED = "closed", "Closed"

    checkout = models.ForeignKey(Checkout, on_delete=models.CASCADE, related_name="loans")
    lot = models.ForeignKey(SeedLot, on_delete=models.PROTECT, related_name="loans")
    packets = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OUT)
    due_on = models.DateField()
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-checkout__created_at", "pk"]

    def __str__(self) -> str:
        return f"{self.checkout.code}: {self.lot.variety.name} × {self.packets}"

    @property
    def variety(self) -> Variety:
        return self.lot.variety

    @property
    def is_overdue(self) -> bool:
        return self.status == self.Status.OUT and self.due_on < timezone.localdate()


class SeedReturn(models.Model):
    """Seed (or a grow report) coming back to the library."""

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Awaiting intake"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"

    class Outcome(models.TextChoices):
        SEED = "seed", "Saved seed"
        NO_SEED = "no_seed", "Grew it, didn't save seed"
        FAILED = "failed", "Crop didn't make it"

    class Amount(models.TextChoices):
        PINCH = "pinch", "A pinch (fewer than 25 seeds)"
        PACKET = "packet", "About one packet"
        SEVERAL = "several", "Enough for a few packets"
        LOTS = "lots", "A jar or more"

    class Grade(models.TextChoices):
        A = "A", "A · Library grade"
        B = "B", "B · Good"
        C = "C", "C · Grower's choice"
        R = "R", "R · Not accepted"

    code = models.CharField(max_length=8, unique=True, editable=False)
    loan = models.ForeignKey(Loan, null=True, blank=True, on_delete=models.SET_NULL, related_name="returns")
    variety = models.ForeignKey(Variety, on_delete=models.PROTECT, related_name="returns")
    borrower = models.ForeignKey(
        Borrower, null=True, blank=True, on_delete=models.SET_NULL, related_name="returns"
    )
    outcome = models.CharField(max_length=10, choices=Outcome.choices, default=Outcome.SEED)
    harvest_year = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1950), MaxValueValidator(2100)]
    )
    amount = models.CharField(max_length=10, choices=Amount.choices, blank=True)
    answers = models.JSONField(default=dict, blank=True)
    grade = models.CharField(max_length=1, choices=Grade.choices, blank=True)
    grade_reasons = models.JSONField(default=list, blank=True)
    may_be_crossed = models.BooleanField(default=False)
    rating = models.PositiveSmallIntegerField(
        "how it grew (1–5)",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    grower_notes = models.TextField(blank=True)
    grown_in = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    channel = models.CharField(max_length=8, choices=Channel.choices, default=Channel.DESK)
    client_ref = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    season = models.PositiveSmallIntegerField(db_index=True, editable=False)
    submitted_at = models.DateTimeField(default=timezone.now, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    intake_notes = models.TextField(blank=True)
    resulting_lot = models.OneToOneField(
        SeedLot, null=True, blank=True, on_delete=models.SET_NULL, related_name="origin_return"
    )

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self) -> str:
        return f"{self.code} · {self.variety.name}"

    def save(self, *args, **kwargs) -> None:
        if not self.season:
            self.season = timezone.localtime(self.submitted_at).year
        _save_with_unique_code(self, codes.return_code, *args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("circulation:return_detail", args=[self.code])

    @property
    def brought_seed(self) -> bool:
        return self.outcome == self.Outcome.SEED

    @property
    def grower_display(self) -> str:
        return self.borrower.display_name if self.borrower_id else "Anonymous grower"
