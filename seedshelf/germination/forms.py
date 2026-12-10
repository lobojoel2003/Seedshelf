from django import forms

from .models import GerminationTest


class StartTestForm(forms.Form):
    seeds_sown = forms.IntegerField(
        label="Seeds counted out",
        min_value=1,
        max_value=400,
        initial=10,
        help_text="Ten makes the maths easy: every sprout is 10%.",
    )
    method = forms.ChoiceField(
        choices=GerminationTest.Method.choices, initial=GerminationTest.Method.PAPER_TOWEL
    )
    started_on = forms.DateField(label="Started on", widget=forms.DateInput(attrs={"type": "date"}))


class CountForm(forms.Form):
    sprouted = forms.IntegerField(label="Seeds sprouted so far", min_value=0)
    counted_on = forms.DateField(label="Date", widget=forms.DateInput(attrs={"type": "date"}))
    note = forms.CharField(label="Note", required=False, max_length=200)


class FinishForm(forms.Form):
    germinated = forms.IntegerField(label="Seeds that sprouted in total", min_value=0)
