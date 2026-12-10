from __future__ import annotations

from django import forms
from django.utils import timezone

from seedshelf.catalog.models import SeedLot, Variety

from .models import Borrower, SeedReturn
from .questions import Question


class BorrowerForm(forms.ModelForm):
    class Meta:
        model = Borrower
        fields = ["card_number", "first_name", "last_name", "email", "phone", "neighborhood", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class DeskCheckoutForm(forms.Form):
    card_number = forms.CharField(
        label="Library card", required=False, help_text="Leave blank for an anonymous checkout."
    )
    neighborhood = forms.CharField(
        label="ZIP code or neighborhood", required=False, help_text="Optional, for local reports."
    )
    lot_codes = forms.CharField(
        label="Packets",
        widget=forms.Textarea(attrs={"rows": 5, "placeholder": "TOM-25-001\nBEA-25-004"}),
        help_text="Scan or type one lot code per line. Repeat a code to lend more than one packet.",
    )

    def clean_lot_codes(self) -> list[tuple[SeedLot, int]]:
        counts: dict[str, int] = {}
        for raw in self.cleaned_data["lot_codes"].splitlines():
            code = raw.strip().rstrip("/").rsplit("/", 1)[-1].upper()
            if code:
                counts[code] = counts.get(code, 0) + 1
        if not counts:
            raise forms.ValidationError("Add at least one lot code.")
        lots = {lot.code: lot for lot in SeedLot.objects.filter(code__in=counts)}
        missing = sorted(set(counts) - set(lots))
        if missing:
            raise forms.ValidationError(f"Unknown lot code: {', '.join(missing)}.")
        return [(lots[code], packets) for code, packets in counts.items()]


class ReturnStartForm(forms.Form):
    code = forms.CharField(label="Receipt code", required=False, help_text="e.g. K7P-4Q2")
    card_number = forms.CharField(label="Library card", required=False)
    variety = forms.ModelChoiceField(
        queryset=Variety.objects.select_related("crop"),
        required=False,
        help_text="No receipt? Choose the variety being returned.",
    )

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("code") or cleaned.get("card_number") or cleaned.get("variety")):
            raise forms.ValidationError("Enter a receipt code or card number, or choose a variety.")
        return cleaned


RATING_CHOICES = [
    ("", "—"),
    ("5", "★★★★★ Thrived"),
    ("4", "★★★★ Did well"),
    ("3", "★★★ OK"),
    ("2", "★★ Struggled"),
    ("1", "★ Poorly"),
]


class ReturnForm(forms.Form):
    """Outcome and notes, plus the crop-specific questions added at runtime."""

    outcome = forms.ChoiceField(
        label="What came back?", choices=SeedReturn.Outcome.choices, widget=forms.RadioSelect
    )
    harvest_year = forms.IntegerField(label="Harvest year", min_value=1950, max_value=2100)
    amount = forms.ChoiceField(
        label="About how much seed?",
        choices=[("", "—"), *SeedReturn.Amount.choices],
        required=False,
    )
    rating = forms.TypedChoiceField(
        label="How did it grow?", choices=RATING_CHOICES, coerce=int, empty_value=None, required=False
    )
    grower_notes = forms.CharField(
        label="Grower's notes",
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "What thrived, what struggled, how it tasted…"}
        ),
        required=False,
    )
    grown_in = forms.CharField(label="Grown in (town or neighborhood)", required=False, max_length=80)

    def __init__(self, *args, questions: list[Question], **kwargs):
        super().__init__(*args, **kwargs)
        self.questions = questions
        self.fields["harvest_year"].initial = timezone.localdate().year
        for question in questions:
            if question.kind == "number":
                field = forms.IntegerField(
                    label=question.prompt,
                    min_value=question.min_value,
                    max_value=question.max_value,
                    required=False,
                    help_text=question.help,
                )
            else:
                field = forms.ChoiceField(
                    label=question.prompt,
                    choices=question.choices,
                    widget=forms.RadioSelect,
                    required=False,
                    help_text=question.help,
                )
            field.widget.attrs["data-question"] = question.key
            if question.show_if:
                field.widget.attrs["data-show-if"] = f"{question.show_if[0]}={question.show_if[1]}"
            self.fields[f"q_{question.key}"] = field

    @property
    def question_fields(self):
        return [self[f"q_{question.key}"] for question in self.questions]

    @property
    def detail_fields(self):
        return [self[name] for name in ["harvest_year", "amount", "rating", "grower_notes", "grown_in"]]

    def raw_answers(self) -> dict:
        return {question.key: self.cleaned_data.get(f"q_{question.key}") for question in self.questions}

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("outcome") == SeedReturn.Outcome.SEED and not cleaned.get("amount"):
            self.add_error("amount", "Roughly how much seed came back?")
        return cleaned


class IntakeForm(forms.Form):
    packets = forms.IntegerField(
        label="Packets made",
        min_value=0,
        max_value=10000,
        initial=0,
        help_text="You can add packets later as you pack the seed.",
    )
    seeds_per_packet = forms.IntegerField(label="Seeds per packet", min_value=1, required=False)
    bulk_grams = forms.DecimalField(
        label="Bulk seed not yet packeted (g)", min_value=0, max_digits=8, decimal_places=1, required=False
    )
    grade = forms.ChoiceField(
        label="Grade",
        choices=[("A", "A · Library grade"), ("B", "B · Good"), ("C", "C · Grower's choice")],
    )
    may_be_crossed = forms.BooleanField(label="Print “may be crossed” on the label", required=False)
    storage_location = forms.CharField(label="Storage location", required=False, max_length=60)
    notes = forms.CharField(label="Intake notes", widget=forms.Textarea(attrs={"rows": 2}), required=False)
