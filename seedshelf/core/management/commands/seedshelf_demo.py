"""Fill an empty Seedshelf with a realistic, fictional seed library.

    python manage.py seedshelf_demo                  # refuses if there is already data
    python manage.py seedshelf_demo --reset          # wipes catalog and lending data first
    python manage.py seedshelf_demo --create-login   # also a "demo" login (see below)

``--create-login`` adds the account ``demo`` / ``seedshelf-demo``. It only runs
in debug mode, where the account is an admin, or with SEEDSHELF_PUBLIC_DEMO=1,
where it is an ordinary volunteer who cannot reach the admin or change accounts.

Everything is generated from a fixed random seed, relative to today's date, so
the dashboard always has returns waiting, tests due and a season to report on.
"""

from __future__ import annotations

import datetime as dt
import random
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from seedshelf.catalog.models import Crop, SeedLot, Variety
from seedshelf.circulation.grading import grade_return
from seedshelf.circulation.models import Borrower, Channel, Checkout, Loan, SeedReturn
from seedshelf.core.models import LibraryProfile
from seedshelf.germination.models import GerminationCount, GerminationTest

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "seedshelf-demo"  # noqa: S105 (published demo password; debug mode only)

VARIETIES = [
    # crop code, name, days, heirloom, local, description
    ("TOM", "Cherokee Purple", 80, True, False, "Dusky purple-pink beefsteak with a rich, smoky flavor."),
    ("TOM", "Amish Paste", 85, True, False, "Large, meaty paste tomato for sauce and canning."),
    (
        "TOM",
        "Riverbend Cherry",
        62,
        False,
        True,
        "Sweet red cherry tomato grown out by local gardeners since 2022. Early and crack-resistant.",
    ),
    ("PEP", "Jimmy Nardello", 80, True, False, "Long, thin Italian frying pepper that ripens sweet and red."),
    (
        "PEP",
        "Fish Pepper",
        80,
        True,
        False,
        "Hot pepper with cream-striped leaves and fruit, from Chesapeake Bay African American cooking.",
    ),
    ("BEA", "Kentucky Wonder", 65, True, False, "Classic pole bean with big yields of flavorful pods."),
    (
        "BEA",
        "Cherokee Trail of Tears",
        85,
        True,
        False,
        "Glossy black dry bean carried by the Cherokee on the Trail of Tears. Good green, too.",
    ),
    (
        "BEA",
        "Good Mother Stallard",
        85,
        True,
        False,
        "Maroon-and-white dry bean that cooks up creamy and rich.",
    ),
    ("PEA", "Lincoln", 67, True, False, "Sweet shelling pea, a garden favorite since 1908."),
    ("LET", "Black Seeded Simpson", 45, True, False, "Fast, frilly, light-green loose-leaf lettuce."),
    (
        "LET",
        "Forellenschluss",
        55,
        True,
        False,
        "Austrian romaine splashed with maroon speckles. Slow to bolt.",
    ),
    ("SQP", "Black Beauty Zucchini", 50, True, False, "Glossy dark-green zucchini on an open bush."),
    (
        "SQP",
        "Delicata",
        100,
        True,
        False,
        "Small cream-and-green striped winter squash with sweet, edible skin.",
    ),
    ("SQB", "Waltham Butternut", 85, False, False, "Reliable butternut that keeps all winter."),
    (
        "COR",
        "Painted Mountain",
        90,
        False,
        True,
        "Hardy, many-colored flour corn bred for short northern seasons.",
    ),
    ("COR", "Glass Gem", 110, False, False, "Translucent, jewel-toned popcorn."),
    ("BAS", "Genovese", 68, True, False, "The classic large-leaf pesto basil."),
    ("SUN", "Mammoth Grey Stripe", 80, True, False, "Towering single heads with big striped seeds."),
    ("CUC", "Boston Pickling", 55, True, False, "Prolific, blocky pickling cucumber from the 1880s."),
    ("BRO", "Lacinato Kale", 60, True, False, "Dark, blistered Tuscan kale; sweeter after frost."),
    (
        "MEL",
        "Minnesota Midget",
        70,
        True,
        False,
        "Softball-size cantaloupe on compact vines; ripens in short seasons.",
    ),
    ("OKR", "Clemson Spineless", 56, False, False, "Dependable green okra without the spines."),
]

SOURCES = [
    "Northfield Seed Co.",
    "Garden club donation",
    "Spring seed swap",
    "Prairie Rose Seeds",
    "Master Gardener donation",
]
FIRST_NAMES = [
    "Maria",
    "James",
    "Aisha",
    "Wei",
    "Priya",
    "Tom",
    "Rosa",
    "Daniel",
    "Keisha",
    "Luis",
    "Hannah",
    "Omar",
    "Grace",
    "Mateo",
    "Fatima",
    "Noah",
    "Ruth",
    "Kenji",
    "Sofia",
    "Andre",
    "Leah",
    "Samuel",
    "Ines",
    "Jamal",
    "Clara",
    "Ravi",
    "Elena",
    "Marcus",
    "Yuki",
    "Patrick",
    "Amara",
    "Diego",
    "Nora",
    "Tariq",
    "Lucia",
    "Ben",
]
LAST_INITIALS = "ABCDEFGHJKLMNPRSTVW"
NEIGHBORHOODS = [
    "Northside",
    "Mill Creek",
    "Riverbend Heights",
    "Old Town",
    "East Hill",
    "Westbrook",
    "Cedar Flats",
]
NOTES = {
    "TOM": [
        "Kept producing right up to frost. Best tomato I've grown.",
        "Some cracking after the August storms, but wonderful flavor.",
        "Early and sweet. The kids ate them straight off the vine.",
        "Grew it in a 5-gallon bucket on my balcony and still saved seed!",
    ],
    "PEP": [
        "Slow start in the cool spring, then loaded with fruit in September.",
        "Fried them with olive oil and salt. Perfect.",
    ],
    "BEA": [
        "Climbed eight feet up the fence!",
        "Heavy yields; I saved the driest pods.",
        "Came up fine even in cold May soil.",
    ],
    "PEA": ["Planted in March, done by July. Very sweet.", "Needed a tall trellis, but worth it."],
    "LET": [
        "Slow to bolt even in the June heat wave.",
        "Beautiful speckled leaves; neighbors asked for seed.",
    ],
    "SQP": [
        "Squash bugs hit hard in August, but I still got six fruits.",
        "Hand-pollinated four flowers with masking tape. Easier than I expected!",
    ],
    "SQB": ["Vine borers got one plant; the other gave nine squash."],
    "COR": [
        "Gorgeous colors. Only 30 plants, so this seed is for fun.",
        "Planted a big block with two neighbors so we'd have enough plants.",
    ],
    "BAS": ["The bees loved the flowers once I let it bolt.", "Made pesto all summer."],
    "SUN": ["Twelve feet tall. The goldfinches found it first."],
    "CUC": ["More pickles than I could jar."],
    "BRO": ["Overwintered under a sheet and flowered in April."],
    "MEL": ["Ripened in early August even in our short season."],
    "OKR": ["Loved the heat wave. Pods got woody if I waited a day too long."],
}


def answers_for(crop: Crop, rng: random.Random, quality: str) -> dict:
    """Plausible answers for a return, steering towards a grade."""
    answers: dict = {}
    if crop.pollination != Crop.Pollination.SELF:
        answers["hand_pollinated"] = "yes" if quality == "A" and rng.random() < 0.5 else "no"
        if answers["hand_pollinated"] == "no":
            answers["neighbors"] = {"A": "none", "B": "far", "C": "near", "R": "far"}[quality]
    else:
        answers["neighbors"] = {"A": "none", "B": rng.choice(["near", "unsure"]), "C": "none", "R": "none"}[
            quality
        ]
    if quality == "B" and crop.pollination != Crop.Pollination.SELF:
        answers["plants"] = max(1, crop.min_plants - 2)
    elif quality == "C" and crop.code == "COR":
        answers["plants"] = 30
    else:
        answers["plants"] = crop.min_plants + rng.randint(0, 6)
    answers["true_to_type"] = "no" if quality == "C" and crop.pollination == Crop.Pollination.SELF else "yes"
    answers["disease"] = "minor" if quality == "B" and rng.random() < 0.3 else "healthy"
    answers["condition"] = (
        "damp" if quality == "R" else ("chaff" if quality == "B" and rng.random() < 0.3 else "dry")
    )
    return answers


class Command(BaseCommand):
    help = "Load a fictional seed library so you can try Seedshelf."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset", action="store_true", help="Delete existing catalog and lending data first."
        )
        parser.add_argument("--seed", type=int, default=2026, help="Random seed (default 2026).")
        parser.add_argument(
            "--create-login",
            action="store_true",
            help=f"Also create the login '{DEMO_USERNAME}' / '{DEMO_PASSWORD}'. Only allowed with "
            "SEEDSHELF_DEBUG=1 (admin account) or SEEDSHELF_PUBLIC_DEMO=1 (volunteer account).",
        )

    def handle(self, *args, **options):
        if options["create_login"] and not (settings.DEBUG or settings.SEEDSHELF_PUBLIC_DEMO):
            raise CommandError(
                "--create-login only works with SEEDSHELF_DEBUG=1 or SEEDSHELF_PUBLIC_DEMO=1, so a "
                "published password never reaches a real seed library."
            )
        if Variety.objects.exists() and not options["reset"]:
            raise CommandError(
                "This database already has varieties. Use --reset to replace them with demo data."
            )
        rng = random.Random(options["seed"])
        with transaction.atomic():
            if options["reset"]:
                GerminationTest.objects.all().delete()
                SeedReturn.objects.all().delete()
                Checkout.objects.all().delete()
                Borrower.objects.all().delete()
                SeedLot.objects.update(parent=None)
                SeedLot.objects.all().delete()
                Variety.objects.all().delete()
            self.build(rng)
        self.stdout.write(
            self.style.SUCCESS(
                f"Demo library ready: {Variety.objects.count()} varieties, {SeedLot.objects.count()} lots, "
                f"{Loan.objects.count()} loans, {SeedReturn.objects.count()} returns."
            )
        )
        if options["create_login"]:
            self.create_login()

    def create_login(self) -> None:
        user, _ = get_user_model().objects.get_or_create(
            username=DEMO_USERNAME, defaults={"first_name": "Demo", "email": "demo@example.org"}
        )
        # On a public demo the account can use every staff screen but not the Django
        # admin, so visitors can't change its password and lock everyone else out.
        admin = settings.DEBUG and not settings.SEEDSHELF_PUBLIC_DEMO
        user.is_staff = admin
        user.is_superuser = admin
        user.set_password(DEMO_PASSWORD)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Sign in as {DEMO_USERNAME} / {DEMO_PASSWORD}."))

    # ------------------------------------------------------------------

    def build(self, rng: random.Random) -> None:
        today = timezone.localdate()
        season = today.year if today.month >= 7 else today.year - 1
        last_season = season - 1
        tz = timezone.get_current_timezone()

        def moment(day: dt.date, hour: int | None = None) -> dt.datetime:
            hour = hour if hour is not None else rng.randint(10, 18)
            return dt.datetime.combine(day, dt.time(hour, rng.randint(0, 59)), tzinfo=tz)

        def spring_day(year: int) -> dt.date:
            return dt.date(year, 3, 1) + dt.timedelta(days=rng.randint(0, 105))

        profile = LibraryProfile.get()
        profile.name = "Riverbend Seed Library"
        profile.host_library = "Riverbend Public Library"
        profile.about = (
            "Our seed library lives in the cabinet by the front desk. Borrow up to five packets, "
            "grow them in your garden or on your balcony, and bring back some seed in the fall."
        )
        profile.contact_email = "seeds@riverbend-library.example"
        profile.return_due_month = 12
        profile.save()

        crops = {crop.code: crop for crop in Crop.objects.all()}
        varieties: list[Variety] = []
        for code, name, days, heirloom, local, description in VARIETIES:
            varieties.append(
                Variety.objects.create(
                    crop=crops[code],
                    name=name,
                    days_to_maturity=days,
                    is_heirloom=heirloom,
                    is_local=local,
                    description=description,
                )
            )

        # First-generation lots from outside the library.
        lots_by_variety: dict[int, list[SeedLot]] = {}
        for variety in varieties:
            first = SeedLot.objects.create(
                variety=variety,
                source=rng.choice([SeedLot.Source.COMMERCIAL, SeedLot.Source.DONATION, SeedLot.Source.SWAP]),
                source_name=rng.choice(SOURCES),
                harvest_year=last_season - rng.randint(0, 1),
                received_on=dt.date(last_season, 2, rng.randint(1, 25)),
                packets_on_hand=rng.randint(6, 18),
                seeds_per_packet=rng.choice([15, 20, 25, 30]),
                status=SeedLot.Status.AVAILABLE,
                storage_location=f"Drawer {rng.randint(1, 6)}",
                labels_need_reprint=False,
            )
            lots_by_variety[variety.pk] = [first]
            # Most lots were tested before this spring; a few are overdue for a retest.
            if rng.random() < 0.15:
                tested = dt.date(last_season, 1, rng.randint(5, 28))
            else:
                tested = dt.date(season, 2, rng.randint(1, 26))
            self._completed_test(first, tested, rng.randint(7, 10), rng)

        # A few lots grown out by borrowers last season (generation 2).
        for variety in varieties:
            if variety.crop.code in {"TOM", "BEA", "LET", "PEA", "COR"} and rng.random() < 0.8:
                parent = lots_by_variety[variety.pk][0]
                child = SeedLot.objects.create(
                    variety=variety,
                    parent=parent,
                    source=SeedLot.Source.RETURN,
                    source_name="Library borrower",
                    harvest_year=last_season,
                    grown_in=rng.choice(NEIGHBORHOODS),
                    received_on=dt.date(last_season, 10, rng.randint(1, 28)),
                    packets_on_hand=rng.randint(2, 8),
                    seeds_per_packet=20,
                    status=SeedLot.Status.AVAILABLE,
                    grade=rng.choice(["A", "A", "B"]),
                    labels_need_reprint=False,
                )
                lots_by_variety[variety.pk].append(child)
                self._completed_test(child, dt.date(season, 1, rng.randint(5, 28)), rng.randint(7, 10), rng)

        # One old lot past its prime, retired after a poor test.
        old = SeedLot.objects.create(
            variety=next(v for v in varieties if v.crop.code == "PEP"),
            source=SeedLot.Source.DONATION,
            source_name="Garden club donation",
            harvest_year=season - 5,
            received_on=dt.date(season - 4, 3, 2),
            packets_on_hand=6,
            status=SeedLot.Status.AVAILABLE,
            labels_need_reprint=False,
        )
        self._completed_test(old, dt.date(season, 2, 20), 3, rng)

        # Borrowers.
        borrowers = []
        for index, first_name in enumerate(FIRST_NAMES):
            borrowers.append(
                Borrower.objects.create(
                    card_number=f"2100{rng.randint(1000000, 9999999)}{index:02d}",
                    first_name=first_name,
                    last_name=rng.choice(LAST_INITIALS),
                    neighborhood=rng.choice(NEIGHBORHOODS),
                )
            )

        # Popularity weights: easy crops get borrowed more.
        weights = []
        for variety in varieties:
            weight = {"easy": 5, "intermediate": 3, "advanced": 1.6}[variety.crop.difficulty]
            if variety.is_local:
                weight += 3
            weights.append(weight + rng.random() * 2)

        all_loans: list[Loan] = []
        for year, visits in [(last_season, 55), (season, 85)]:
            profile_due = profile.due_date_for(dt.date(year, 4, 1))
            for _ in range(visits):
                anonymous = rng.random() < 0.28
                borrower = None if anonymous else rng.choice(borrowers)
                checkout = Checkout.objects.create(
                    borrower=borrower,
                    neighborhood=rng.choice(NEIGHBORHOODS) if anonymous and rng.random() < 0.7 else "",
                    channel=Channel.KIOSK if rng.random() < 0.85 else Channel.DESK,
                    created_at=moment(spring_day(year)),
                )
                chosen = set()
                for _ in range(rng.choice([1, 2, 2, 3, 3, 4, 5])):
                    variety = rng.choices(varieties, weights=weights)[0]
                    if variety.pk in chosen:
                        continue
                    chosen.add(variety.pk)
                    lot = lots_by_variety[variety.pk][0]
                    all_loans.append(
                        Loan.objects.create(checkout=checkout, lot=lot, packets=1, due_on=profile_due)
                    )

        # Returns: last season mostly settled, this season with some still in the drop box.
        intake_cutoff = today - dt.timedelta(days=9)
        for loan in all_loans:
            year = loan.checkout.season
            roll = rng.random()
            crop = loan.lot.crop
            return_chance = {"easy": 0.52, "intermediate": 0.34, "advanced": 0.2}[crop.difficulty]
            if roll < return_chance:
                outcome = SeedReturn.Outcome.SEED
            elif roll < return_chance + 0.17:
                outcome = rng.choice(
                    [SeedReturn.Outcome.NO_SEED, SeedReturn.Outcome.NO_SEED, SeedReturn.Outcome.FAILED]
                )
            else:
                if year == last_season and rng.random() < 0.7:
                    loan.status = Loan.Status.CLOSED
                    loan.closed_at = moment(dt.date(year, 12, 15))
                    loan.save(update_fields=["status", "closed_at"])
                continue
            submitted_day = dt.date(year, 8, 20) + dt.timedelta(days=rng.randint(0, 100))
            if year == season and outcome == SeedReturn.Outcome.SEED and rng.random() < 0.12:
                submitted_day = today - dt.timedelta(days=rng.randint(0, 7))
            if submitted_day > today:
                submitted_day = today - dt.timedelta(days=rng.randint(0, 6))
            submitted = moment(submitted_day)
            notes_bank = NOTES.get(crop.code, ["Grew well for me."])
            seed_return = SeedReturn(
                loan=loan,
                variety=loan.lot.variety,
                borrower=loan.checkout.borrower,
                outcome=outcome,
                harvest_year=year,
                rating=rng.choice([3, 4, 4, 5, 5])
                if outcome != SeedReturn.Outcome.FAILED
                else rng.choice([1, 2]),
                grower_notes=rng.choice(notes_bank) if rng.random() < 0.55 else "",
                grown_in=rng.choice(NEIGHBORHOODS),
                channel=Channel.KIOSK if rng.random() < 0.8 else Channel.DESK,
                submitted_at=submitted,
            )
            if outcome == SeedReturn.Outcome.SEED:
                quality = rng.choices(["A", "B", "C", "R"], weights=[55, 28, 13, 4])[0]
                answers = answers_for(crop, rng, quality)
                result = grade_return(crop, loan.lot.variety, answers)
                seed_return.answers = answers
                seed_return.grade = result.grade
                seed_return.grade_reasons = result.reasons
                seed_return.may_be_crossed = result.may_be_crossed
                seed_return.amount = rng.choice(["packet", "several", "several", "lots"])
                loan.status = Loan.Status.RETURNED
            else:
                seed_return.status = SeedReturn.Status.ACCEPTED
                seed_return.processed_at = submitted
                loan.status = Loan.Status.REPORTED
            loan.closed_at = submitted
            loan.save(update_fields=["status", "closed_at"])
            seed_return.save()

            if outcome != SeedReturn.Outcome.SEED:
                continue
            if submitted.date() >= intake_cutoff and year == season:
                continue  # still waiting in the drop box
            if seed_return.grade == "R":
                seed_return.status = SeedReturn.Status.DECLINED
                seed_return.processed_at = submitted + dt.timedelta(days=3)
                seed_return.intake_notes = "Still damp; asked the grower to dry it and bring it back."
                seed_return.save()
                continue
            lot = SeedLot.objects.create(
                variety=seed_return.variety,
                parent=loan.lot,
                source=SeedLot.Source.RETURN,
                source_name="Library borrower",
                harvest_year=year,
                grown_in=seed_return.grown_in,
                received_on=(submitted + dt.timedelta(days=rng.randint(2, 8))).date(),
                packets_on_hand=rng.randint(1, 5),
                bulk_grams=Decimal(rng.randint(5, 60)),
                seeds_per_packet=20,
                status=SeedLot.Status.TESTING,
                grade=seed_return.grade,
                may_be_crossed=seed_return.may_be_crossed,
                labels_need_reprint=True,
            )
            seed_return.status = SeedReturn.Status.ACCEPTED
            seed_return.processed_at = submitted + dt.timedelta(days=4)
            seed_return.resulting_lot = lot
            seed_return.save()
            if year == last_season:
                tested_on = dt.date(season, rng.randint(1, 2), rng.randint(1, 27))
                self._completed_test(lot, tested_on, rng.randint(6, 10), rng)
            elif lot.received_on < today - dt.timedelta(days=30):
                tested_on = lot.received_on + dt.timedelta(days=rng.randint(10, 30))
                self._completed_test(lot, tested_on, rng.randint(6, 10), rng)

        # A few germination tests running right now.
        waiting = list(SeedLot.objects.filter(status=SeedLot.Status.TESTING).order_by("received_on")[:4])
        for index, lot in enumerate(waiting[:3]):
            started = today - dt.timedelta(days=lot.crop.germ_days_min + index)
            test = GerminationTest.objects.create(lot=lot, seeds_sown=10, started_on=started)
            if index:
                GerminationCount.objects.create(
                    test=test,
                    counted_on=started + dt.timedelta(days=lot.crop.germ_days_min),
                    sprouted=rng.randint(3, 6),
                )

        # A handful of fresh germination results are waiting to be printed.
        SeedLot.objects.filter(status=SeedLot.Status.AVAILABLE).update(labels_need_reprint=False)
        recent = list(
            SeedLot.objects.filter(
                status=SeedLot.Status.AVAILABLE, germination_tested_on__gte=today - dt.timedelta(days=40)
            )
        )
        for lot in rng.sample(recent, min(8, len(recent))):
            lot.labels_need_reprint = True
            lot.save(update_fields=["labels_need_reprint"])

        # Shelf counts reflect what went out this season.
        for lots in lots_by_variety.values():
            first = lots[0]
            lent = Loan.objects.filter(lot=first, checkout__season=season).count()
            first.packets_on_hand = max(0, first.packets_on_hand - lent // 3)
            first.save(update_fields=["packets_on_hand"])

    def _completed_test(self, lot: SeedLot, completed: dt.date, germinated: int, rng: random.Random) -> None:
        started = completed - dt.timedelta(days=lot.crop.germ_days_max)
        test = GerminationTest.objects.create(
            lot=lot,
            seeds_sown=10,
            started_on=started,
            completed_on=completed,
            germinated=germinated,
            status=GerminationTest.Status.COMPLETE,
        )
        GerminationCount.objects.create(
            test=test,
            counted_on=started + dt.timedelta(days=lot.crop.germ_days_min),
            sprouted=max(0, germinated - rng.randint(1, 4)),
        )
        GerminationCount.objects.create(
            test=test, counted_on=completed, sprouted=germinated, note="Final count"
        )
        threshold = LibraryProfile.get().min_germination_rate
        lot.germination_rate = germinated * 10
        lot.germination_tested_on = completed
        if lot.germination_rate >= threshold:
            if lot.status == SeedLot.Status.TESTING:
                lot.status = SeedLot.Status.AVAILABLE
        else:
            lot.status = SeedLot.Status.RETIRED
        lot.save()
