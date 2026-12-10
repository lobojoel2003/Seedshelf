"""Grade returned seed from the grower's answers.

Grades, best to worst:

* **A · Library grade**: isolation and population guidelines met.
* **B · Good**: a minor concern (few plants, some chaff, isolation unknown for
  a self-pollinating crop). Still lent after a germination test.
* **C · Grower's choice**: may be crossed or off-type. Lent with a
  "may be crossed" note on the label, for growers who like a surprise.
* **R · Not accepted**: can't be stored as it is (damp or moldy seed).

The grade is a recommendation for the volunteer doing intake, who can override it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from seedshelf.catalog.models import Crop, Variety

ORDER = {"A": 0, "B": 1, "C": 2, "R": 3}

SUMMARIES = {
    "A": (
        "Library grade",
        "Meets the isolation and population guidelines. Test germination, then lend.",
    ),
    "B": ("Good", "A minor concern is noted below. Test germination, then lend."),
    "C": (
        "Grower's choice",
        "May be crossed or off-type. Lend it with a “may be crossed” note on the label.",
    ),
    "R": ("Not accepted", "This seed can't go into the collection as it is."),
}


@dataclass(frozen=True)
class Finding:
    level: str
    text: str

    def as_dict(self) -> dict:
        return {"level": self.level, "text": self.text}


@dataclass
class GradeResult:
    grade: str
    findings: list[Finding] = field(default_factory=list)
    may_be_crossed: bool = False

    @property
    def title(self) -> str:
        return SUMMARIES[self.grade][0]

    @property
    def summary(self) -> str:
        return SUMMARIES[self.grade][1]

    @property
    def reasons(self) -> list[dict]:
        return [finding.as_dict() for finding in self.findings]


def grade_return(crop: Crop, variety: Variety, answers: dict) -> GradeResult:
    findings: list[Finding] = []
    crossed = False
    distance = crop.isolation_display
    name = crop.short_name.lower()
    self_pollinating = crop.pollination == Crop.Pollination.SELF

    def add(level: str, text: str) -> None:
        findings.append(Finding(level, text))

    if variety.is_hybrid:
        add("C", f"{variety.name} is a hybrid (F1), so saved seed won't come true to type.")
        crossed = True

    condition = answers.get("condition")
    if condition == "damp":
        add(
            "R",
            "Seed must be completely dry before storage. Spread it out somewhere airy for "
            "another week or two, then bring it back.",
        )
    elif condition == "chaff":
        add("B", "Needs a little more cleaning before it's packeted.")

    protected = answers.get("hand_pollinated") == "yes"
    neighbors = answers.get("neighbors")
    if not self_pollinating and protected:
        add("A", "Hand-pollinated or protected, so no crossing is expected.")
    elif neighbors in {"none", "far"}:
        add("A", f"Isolated from {crop.cross_group}.")
    elif neighbors == "near":
        if self_pollinating:
            add("B", f"Other varieties grew closer than {distance}; an occasional cross is possible.")
        else:
            add("C", f"Grown within {distance} of {crop.cross_group}, so it may be crossed.")
            crossed = True
    elif neighbors == "unsure":
        if self_pollinating:
            add("B", f"Isolation unknown, though {name} seldom crosses.")
        else:
            add("C", f"Isolation unknown, and {name} crosses readily, so it may be crossed.")
            crossed = True

    plants = answers.get("plants")
    if isinstance(plants, int):
        plural = "" if plants == 1 else "s"
        if plants >= crop.min_plants:
            add("A", f"Saved from {plants} plant{plural} (guideline: {crop.min_plants} or more).")
        elif crop.pollination == Crop.Pollination.WIND and plants * 2 < crop.min_plants:
            add(
                "C",
                f"Saved from only {plants} plant{plural}; {name} loses vigor in small "
                f"populations (guideline: {crop.min_plants} or more).",
            )
        else:
            add(
                "B",
                f"Saved from {plants} plant{plural}; {crop.min_plants} or more keeps the variety vigorous.",
            )

    true_to_type = answers.get("true_to_type")
    if true_to_type == "no":
        add("C", "Some plants looked different from the variety, a sign of a cross or mix-up.")
        crossed = True
    elif true_to_type == "unsure":
        add("B", "Trueness to type wasn't confirmed.")

    disease = answers.get("disease")
    if disease == "sick":
        add("C", "Saved from diseased plants; some diseases travel on seed. Inspect before lending.")
    elif disease == "minor":
        add("B", "Minor pests or spots were noted on the parent plants.")

    grade = max((finding.level for finding in findings), key=ORDER.__getitem__, default="A")
    findings.sort(key=lambda finding: -ORDER[finding.level])
    return GradeResult(grade=grade, findings=findings, may_be_crossed=crossed)
