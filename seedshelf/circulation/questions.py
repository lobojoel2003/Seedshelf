"""Crop-specific questions asked when seed comes back.

The questions adapt to how the crop is pollinated: a tomato grower is asked how
close other tomatoes were, a squash grower whether they hand-pollinated, a corn
grower whether a neighbor's corn tasselled nearby. The answers feed
:func:`seedshelf.circulation.grading.grade_return`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from seedshelf.catalog.models import Crop

YES_NO = (("yes", "Yes"), ("no", "No"))


@dataclass(frozen=True)
class Question:
    key: str
    prompt: str
    kind: str = "choice"  # "choice" or "number"
    choices: tuple[tuple[str, str], ...] = ()
    help: str = ""
    show_if: tuple[str, str] | None = None
    min_value: int | None = None
    max_value: int | None = None

    def applies(self, answers: dict) -> bool:
        if self.show_if is None:
            return True
        key, value = self.show_if
        return answers.get(key) == value

    def as_dict(self) -> dict:
        data = asdict(self)
        data["choices"] = [{"value": v, "label": label} for v, label in self.choices]
        data["show_if"] = {"key": self.show_if[0], "value": self.show_if[1]} if self.show_if else None
        return data


def _protection_prompt(crop: Crop) -> str:
    family = crop.family
    if family == "Cucurbitaceae":
        return "Did you hand-pollinate and tape the flowers shut?"
    if crop.code == "COR":
        return "Did you bag the ears and tassels and hand-pollinate?"
    if crop.pollination == Crop.Pollination.WIND:
        return "Did you bag the flower stalks so no outside pollen got in?"
    if family in {"Brassicaceae", "Apiaceae", "Amaryllidaceae"}:
        return "Did you grow them under insect netting or a cage?"
    return "Did you hand-pollinate, bag or cage the flowers?"


def questions_for(crop: Crop) -> list[Question]:
    """The grading questions for seed saved from ``crop``, in the order they are asked."""
    distance = crop.isolation_display
    name = crop.short_name.lower()
    questions: list[Question] = []
    neighbor_condition = None

    if crop.pollination != Crop.Pollination.SELF:
        questions.append(
            Question(
                key="hand_pollinated",
                prompt=_protection_prompt(crop),
                choices=YES_NO,
                help=(
                    f"{crop.short_name} is {crop.get_pollination_display().lower()}, so it "
                    f"crosses with {crop.cross_group}."
                ),
            )
        )
        neighbor_condition = ("hand_pollinated", "no")
        neighbor_prompt = (
            f"How close were {crop.cross_group} flowering at the same time, yours or a neighbor's?"
        )
    else:
        neighbor_prompt = f"How close were {crop.cross_group}, yours or a neighbor's?"

    questions.append(
        Question(
            key="neighbors",
            prompt=neighbor_prompt,
            choices=(
                ("none", "None that I know of"),
                ("far", f"Farther than {distance}"),
                ("near", f"Closer than {distance}"),
                ("unsure", "Not sure"),
            ),
            help=f"The guideline for {name} is at least {distance}.",
            show_if=neighbor_condition,
        )
    )
    questions.append(
        Question(
            key="plants",
            prompt=f"How many {name} plants did you save seed from?",
            kind="number",
            help=f"{crop.min_plants} or more keeps the variety vigorous.",
            min_value=1,
            max_value=10000,
        )
    )
    questions.append(
        Question(
            key="true_to_type",
            prompt="Did the plants look and taste like the variety described?",
            choices=(("yes", "Yes"), ("no", "Some looked different"), ("unsure", "Not sure")),
        )
    )
    questions.append(
        Question(
            key="disease",
            prompt="How healthy were the plants you saved from?",
            choices=(
                ("healthy", "Healthy"),
                ("minor", "A few spots or pests"),
                ("sick", "Noticeably diseased"),
            ),
        )
    )
    questions.append(
        Question(
            key="condition",
            prompt="How is the seed now?",
            choices=(
                ("dry", "Dry and clean"),
                ("chaff", "Dry, with some chaff or pulp"),
                ("damp", "Still damp, or any mold"),
            ),
            help="Seed should snap or shatter, not bend, when it's dry enough to store.",
        )
    )
    return questions


@dataclass
class CleanedAnswers:
    answers: dict = field(default_factory=dict)
    errors: dict = field(default_factory=dict)

    @property
    def is_valid(self) -> bool:
        return not self.errors


def clean_answers(crop: Crop, raw: dict) -> CleanedAnswers:
    """Validate raw answers (from a form or JSON) against the crop's questions."""
    result = CleanedAnswers()
    for question in questions_for(crop):
        if not question.applies(result.answers):
            continue
        value = raw.get(question.key)
        if value in (None, ""):
            result.errors[question.key] = "Please answer this question."
            continue
        if question.kind == "number":
            try:
                number = int(str(value).strip())
            except ValueError:
                result.errors[question.key] = "Please enter a whole number."
                continue
            low = question.min_value if question.min_value is not None else 0
            high = question.max_value if question.max_value is not None else 10**6
            if not low <= number <= high:
                result.errors[question.key] = f"Please enter a number from {low} to {high}."
                continue
            result.answers[question.key] = number
        else:
            allowed = {choice for choice, _ in question.choices}
            if str(value) not in allowed:
                result.errors[question.key] = "Please choose one of the options."
                continue
            result.answers[question.key] = str(value)
    return result


def describe_answers(crop: Crop, answers: dict) -> list[tuple[str, str]]:
    """(prompt, answer label) pairs for display."""
    rows = []
    for question in questions_for(crop):
        if question.key not in answers:
            continue
        value = answers[question.key]
        label = dict(question.choices).get(str(value), str(value))
        rows.append((question.prompt, label))
    return rows
