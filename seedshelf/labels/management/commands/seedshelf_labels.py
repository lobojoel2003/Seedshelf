"""Render packet labels to a file from the command line.

python manage.py seedshelf_labels --queue --output labels.pdf
python manage.py seedshelf_labels TOM-25-001 BEA-25-003 --copies 10 --format thermal-62x29 --output out.pdf
python manage.py seedshelf_labels --queue --format zpl-2.25x1.25 --output labels.zpl --mark-printed
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from seedshelf.catalog.models import SeedLot
from seedshelf.core.models import LibraryProfile
from seedshelf.labels.content import label_for
from seedshelf.labels.formats import DEFAULT_FORMAT, FORMATS
from seedshelf.labels.render import render_pdf, render_zpl


class Command(BaseCommand):
    help = "Render packet labels (PDF or ZPL) for chosen lots, the print queue, or every lot on the shelf."

    def add_arguments(self, parser):
        parser.add_argument("codes", nargs="*", help="Lot codes to print.")
        parser.add_argument("--queue", action="store_true", help="Lots waiting in the label print queue.")
        parser.add_argument("--available", action="store_true", help="Every lot on the shelf.")
        parser.add_argument("--format", default=DEFAULT_FORMAT, choices=sorted(FORMATS), help="Label stock.")
        parser.add_argument(
            "--copies", type=int, default=0, help="Copies per lot (default: packets on hand)."
        )
        parser.add_argument("--skip", type=int, default=0, help="Used positions to skip on the first sheet.")
        parser.add_argument(
            "--base-url", default="", help="Address for QR codes (default: profile or settings)."
        )
        parser.add_argument("--output", required=True, help="File to write.")
        parser.add_argument(
            "--mark-printed", action="store_true", help="Take the lots out of the print queue."
        )

    def handle(self, *args, **options):
        lots = SeedLot.objects.select_related("variety__crop")
        if options["codes"]:
            codes = [code.upper() for code in options["codes"]]
            lots = lots.filter(code__in=codes)
            missing = sorted(set(codes) - set(lots.values_list("code", flat=True)))
            if missing:
                raise CommandError(f"Unknown lot code: {', '.join(missing)}")
        elif options["queue"]:
            lots = lots.filter(labels_need_reprint=True, status=SeedLot.Status.AVAILABLE)
        elif options["available"]:
            lots = lots.filter(status=SeedLot.Status.AVAILABLE, packets_on_hand__gt=0)
        else:
            raise CommandError("Name lot codes, or use --queue or --available.")
        lots = list(lots)
        if not lots:
            raise CommandError("No lots to print.")

        profile = LibraryProfile.get()
        base_url = (options["base_url"] or profile.public_url or settings.SEEDSHELF_PUBLIC_URL).rstrip("/")
        if not base_url:
            self.stderr.write("No public URL configured; QR codes will hold a relative link. Use --base-url.")
        labels = []
        for lot in lots:
            copies = options["copies"] or max(1, lot.packets_on_hand)
            labels.extend([label_for(lot, base_url, profile)] * copies)

        fmt = FORMATS[options["format"]]
        output = Path(options["output"])
        if fmt.kind == "zpl":
            output.write_text(render_zpl(labels, fmt), encoding="utf-8")
        else:
            output.write_bytes(render_pdf(labels, fmt, skip=options["skip"]))
        if options["mark_printed"]:
            SeedLot.objects.filter(pk__in=[lot.pk for lot in lots]).update(labels_need_reprint=False)
        self.stdout.write(
            self.style.SUCCESS(
                f"Wrote {len(labels)} label(s) for {len(lots)} lot(s) to {output} ({fmt.name})."
            )
        )
