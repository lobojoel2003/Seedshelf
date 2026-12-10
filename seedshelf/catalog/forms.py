from __future__ import annotations

from django import forms
from django.utils import timezone

from .models import SeedLot, Variety

LABEL_FIELDS = {"variety", "harvest_year", "source", "source_name", "may_be_crossed", "germination_rate"}


class VarietyForm(forms.ModelForm):
    class Meta:
        model = Variety
        fields = [
            "crop",
            "name",
            "description",
            "days_to_maturity",
            "is_heirloom",
            "is_local",
            "is_hybrid",
            "origin",
            "growing_notes",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "origin": forms.Textarea(attrs={"rows": 3}),
            "growing_notes": forms.Textarea(attrs={"rows": 3}),
        }


class SeedLotCreateForm(forms.ModelForm):
    supplier_germination = forms.IntegerField(
        label="Germination rate from the packet or supplier (%)",
        min_value=0,
        max_value=100,
        required=False,
        help_text="If you already know it, the lot goes straight onto the shelf. "
        "Otherwise it waits for a germination test.",
    )
    start_test = forms.BooleanField(label="Start a germination test now", required=False, initial=False)

    class Meta:
        model = SeedLot
        fields = [
            "variety",
            "source",
            "source_name",
            "harvest_year",
            "grown_in",
            "received_on",
            "packets_on_hand",
            "seeds_per_packet",
            "bulk_grams",
            "storage_location",
            "may_be_crossed",
            "notes",
        ]
        widgets = {
            "received_on": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["variety"].queryset = Variety.objects.select_related("crop")
        self.fields["harvest_year"].initial = timezone.localdate().year - 1
        self.fields["packets_on_hand"].label = "Packets ready to lend"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("supplier_germination") is not None and cleaned.get("start_test"):
            self.add_error("start_test", "You already have a germination rate for this lot.")
        return cleaned

    def save(self, commit: bool = True) -> SeedLot:
        lot = super().save(commit=False)
        rate = self.cleaned_data.get("supplier_germination")
        if rate is not None:
            lot.germination_rate = rate
            lot.germination_tested_on = lot.received_on
            lot.status = SeedLot.Status.AVAILABLE
        else:
            lot.status = SeedLot.Status.TESTING
        lot.labels_need_reprint = True
        if commit:
            lot.save()
        return lot


class SeedLotUpdateForm(forms.ModelForm):
    class Meta:
        model = SeedLot
        fields = [
            "source",
            "source_name",
            "harvest_year",
            "grown_in",
            "packets_on_hand",
            "seeds_per_packet",
            "bulk_grams",
            "status",
            "grade",
            "may_be_crossed",
            "storage_location",
            "notes",
        ]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def save(self, commit: bool = True) -> SeedLot:
        lot = super().save(commit=False)
        if LABEL_FIELDS & set(self.changed_data):
            lot.labels_need_reprint = True
        if commit:
            lot.save()
        return lot
