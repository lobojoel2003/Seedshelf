"""End-of-season numbers: what went out, what came back, and what thrived."""

from __future__ import annotations

from dataclasses import dataclass, field

from django.db.models import Avg, Count, Q, Sum

from seedshelf.catalog.models import SeedLot
from seedshelf.circulation.models import Checkout, Loan, SeedReturn
from seedshelf.germination.models import GerminationTest


@dataclass
class VarietyRow:
    variety_id: int
    name: str
    crop: str
    emoji: str
    slug: str
    packets: int
    loans: int
    returned: int

    @property
    def return_rate(self) -> int | None:
        return round(100 * self.returned / self.loans) if self.loans else None


@dataclass
class ThrivedRow:
    name: str
    crop: str
    emoji: str
    slug: str
    reports: int
    average: float


@dataclass
class SeasonReport:
    year: int
    checkouts: int = 0
    loans: int = 0
    packets_lent: int = 0
    borrowers: int = 0
    anonymous_visits: int = 0
    loans_with_seed_back: int = 0
    loans_reported: int = 0
    returns_received: int = 0
    grade_counts: dict[str, int] = field(default_factory=dict)
    lots_from_returns: int = 0
    packets_from_returns: int = 0
    tests_completed: int = 0
    average_germination: int | None = None
    tests_below_threshold: int = 0
    most_borrowed: list[VarietyRow] = field(default_factory=list)
    by_crop: list[dict] = field(default_factory=list)
    thrived: list[ThrivedRow] = field(default_factory=list)
    notes: list[SeedReturn] = field(default_factory=list)

    @property
    def return_rate(self) -> int | None:
        """Share of loans that came back as seed."""
        return round(100 * self.loans_with_seed_back / self.loans) if self.loans else None

    @property
    def report_back_rate(self) -> int | None:
        """Share of loans that came back as seed or as a grow report."""
        if not self.loans:
            return None
        return round(100 * (self.loans_with_seed_back + self.loans_reported) / self.loans)

    @property
    def max_packets(self) -> int:
        return max((row.packets for row in self.most_borrowed), default=0)


def available_seasons() -> list[int]:
    years = set(Checkout.objects.values_list("season", flat=True).distinct())
    years |= set(SeedReturn.objects.values_list("season", flat=True).distinct())
    return sorted(years, reverse=True)


def season_report(year: int, *, threshold: int = 60, top: int = 10) -> SeasonReport:
    report = SeasonReport(year=year)
    checkouts = Checkout.objects.filter(season=year)
    loans = Loan.objects.filter(checkout__season=year)

    report.checkouts = checkouts.count()
    report.loans = loans.count()
    report.packets_lent = loans.aggregate(total=Sum("packets"))["total"] or 0
    report.borrowers = checkouts.exclude(borrower=None).values("borrower").distinct().count()
    report.anonymous_visits = checkouts.filter(borrower=None).count()
    report.loans_with_seed_back = loans.filter(status=Loan.Status.RETURNED).count()
    report.loans_reported = loans.filter(status=Loan.Status.REPORTED).count()

    rows = (
        loans.values(
            "lot__variety_id",
            "lot__variety__name",
            "lot__variety__slug",
            "lot__variety__crop__name",
            "lot__variety__crop__emoji",
        )
        .annotate(
            packets=Sum("packets"),
            loan_count=Count("id"),
            returned=Count("id", filter=Q(status=Loan.Status.RETURNED)),
        )
        .order_by("-packets", "-loan_count", "lot__variety__name")[:top]
    )
    report.most_borrowed = [
        VarietyRow(
            variety_id=row["lot__variety_id"],
            name=row["lot__variety__name"],
            crop=row["lot__variety__crop__name"],
            emoji=row["lot__variety__crop__emoji"],
            slug=row["lot__variety__slug"],
            packets=row["packets"],
            loans=row["loan_count"],
            returned=row["returned"],
        )
        for row in rows
    ]
    report.by_crop = list(
        loans.values("lot__variety__crop__name", "lot__variety__crop__emoji")
        .annotate(
            packets=Sum("packets"),
            loan_count=Count("id"),
            returned=Count("id", filter=Q(status=Loan.Status.RETURNED)),
        )
        .order_by("-packets", "lot__variety__crop__name")
    )
    for row in report.by_crop:
        row["return_rate"] = round(100 * row["returned"] / row["loan_count"]) if row["loan_count"] else None

    returns = SeedReturn.objects.filter(season=year)
    seed_returns = returns.filter(outcome=SeedReturn.Outcome.SEED)
    report.returns_received = seed_returns.count()
    report.grade_counts = {grade: seed_returns.filter(grade=grade).count() for grade in ["A", "B", "C", "R"]}
    from_returns = SeedLot.objects.filter(origin_return__season=year)
    report.lots_from_returns = from_returns.count()
    report.packets_from_returns = (
        SeedLot.objects.filter(origin_return__season=year).aggregate(total=Sum("packets_on_hand"))["total"]
        or 0
    )

    tests = GerminationTest.objects.filter(status=GerminationTest.Status.COMPLETE, completed_on__year=year)
    report.tests_completed = tests.count()
    rates = [test.rate for test in tests if test.rate is not None]
    report.average_germination = round(sum(rates) / len(rates)) if rates else None
    report.tests_below_threshold = sum(1 for rate in rates if rate < threshold)

    thrived = (
        returns.exclude(rating=None)
        .values("variety__name", "variety__slug", "variety__crop__name", "variety__crop__emoji")
        .annotate(reports=Count("id"), average=Avg("rating"))
        .order_by("-average", "-reports", "variety__name")[:top]
    )
    report.thrived = [
        ThrivedRow(
            name=row["variety__name"],
            crop=row["variety__crop__name"],
            emoji=row["variety__crop__emoji"],
            slug=row["variety__slug"],
            reports=row["reports"],
            average=round(row["average"], 1),
        )
        for row in thrived
    ]
    report.notes = list(
        returns.exclude(grower_notes="")
        .select_related("variety__crop")
        .order_by("-rating", "-submitted_at")[:40]
    )
    return report
