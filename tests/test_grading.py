import pytest

from seedshelf.catalog.models import Crop
from seedshelf.circulation.grading import grade_return
from seedshelf.circulation.questions import clean_answers, describe_answers, questions_for

pytestmark = pytest.mark.django_db

GOOD = {"plants": 50, "true_to_type": "yes", "disease": "healthy", "condition": "dry"}


def keys(crop):
    return [question.key for question in questions_for(crop)]


def test_self_pollinated_crops_skip_hand_pollination(tomato):
    assert keys(tomato) == ["neighbors", "plants", "true_to_type", "disease", "condition"]
    neighbors = questions_for(tomato)[0]
    assert "3 m (10 ft)" in neighbors.choices[2][1]
    assert neighbors.show_if is None


def test_outcrossing_crops_ask_about_hand_pollination(squash, corn):
    assert keys(squash)[0] == "hand_pollinated"
    assert "tape" in questions_for(squash)[0].prompt
    assert "bag the ears" in questions_for(corn)[0].prompt
    assert questions_for(squash)[1].show_if == ("hand_pollinated", "no")
    kale = Crop.objects.get(code="BRO")
    assert "netting" in questions_for(kale)[0].prompt
    spinach = Crop.objects.get(code="SPI")
    assert "flower stalks" in questions_for(spinach)[0].prompt
    basil = Crop.objects.get(code="BAS")
    assert "hand-pollinate, bag or cage" in questions_for(basil)[0].prompt


def test_question_serialization(squash):
    data = questions_for(squash)[1].as_dict()
    assert data["show_if"] == {"key": "hand_pollinated", "value": "no"}
    assert data["choices"][0] == {"value": "none", "label": "None that I know of"}
    assert questions_for(squash)[0].as_dict()["show_if"] is None


def test_clean_answers_validates_and_skips_conditional_questions(squash):
    result = clean_answers(squash, {"hand_pollinated": "yes", **GOOD, "plants": "8"})
    assert result.is_valid
    assert "neighbors" not in result.answers
    assert result.answers["plants"] == 8

    result = clean_answers(squash, {"hand_pollinated": "no", "plants": "lots", "condition": "soggy"})
    assert not result.is_valid
    assert set(result.errors) == {"neighbors", "plants", "true_to_type", "disease", "condition"}
    assert "whole number" in result.errors["plants"]
    assert "options" in result.errors["condition"]

    result = clean_answers(squash, {"hand_pollinated": "yes", **GOOD, "plants": 0})
    assert "from 1 to" in result.errors["plants"]


def test_describe_answers(tomato):
    rows = describe_answers(tomato, {"neighbors": "far", "plants": 4})
    assert rows[0][1] == "Farther than 3 m (10 ft)"
    assert rows[1] == ("How many tomato plants did you save seed from?", "4")


def test_library_grade(tomato, variety):
    result = grade_return(tomato, variety, {"neighbors": "none", **GOOD})
    assert result.grade == "A"
    assert result.title == "Library grade"
    assert not result.may_be_crossed
    assert all(finding["level"] == "A" for finding in result.reasons)


def test_hand_pollinated_squash_is_library_grade(squash, make_variety):
    variety = make_variety("SQP", "Delicata")
    result = grade_return(squash, variety, {"hand_pollinated": "yes", **GOOD})
    assert result.grade == "A"
    assert "no crossing" in result.findings[0].text


def test_squash_near_neighbors_may_be_crossed(squash, make_variety):
    variety = make_variety("SQP", "Delicata")
    result = grade_return(squash, variety, {"hand_pollinated": "no", "neighbors": "near", **GOOD})
    assert result.grade == "C"
    assert result.may_be_crossed
    assert "may be crossed" in result.findings[0].text
    assert "label" in result.summary


def test_unknown_isolation(squash, tomato, variety, make_variety):
    assert grade_return(squash, make_variety("SQP", "Zuke"), {"neighbors": "unsure", **GOOD}).grade == "C"
    tomato_result = grade_return(tomato, variety, {"neighbors": "unsure", **GOOD})
    assert tomato_result.grade == "B"
    assert not tomato_result.may_be_crossed


def test_self_pollinated_near_neighbors_is_only_minor(tomato, variety):
    result = grade_return(tomato, variety, {"neighbors": "near", **GOOD})
    assert result.grade == "B"
    assert not result.may_be_crossed


def test_small_corn_population_loses_vigor(corn, make_variety):
    variety = make_variety("COR", "Painted Mountain")
    result = grade_return(corn, variety, {"hand_pollinated": "no", "neighbors": "none", **GOOD, "plants": 30})
    assert result.grade == "C"
    assert "vigor" in result.findings[0].text
    result = grade_return(corn, variety, {"hand_pollinated": "no", "neighbors": "none", **GOOD, "plants": 60})
    assert result.grade == "B"


def test_few_plants_of_a_self_pollinator(tomato, variety):
    result = grade_return(tomato, variety, {"neighbors": "none", **GOOD, "plants": 1})
    assert result.grade == "B"
    assert "1 plant;" in result.findings[0].text


@pytest.mark.parametrize(
    ("changes", "grade"),
    [
        ({"condition": "damp"}, "R"),
        ({"condition": "chaff"}, "B"),
        ({"true_to_type": "no"}, "C"),
        ({"true_to_type": "unsure"}, "B"),
        ({"disease": "sick"}, "C"),
        ({"disease": "minor"}, "B"),
    ],
)
def test_condition_type_and_health(tomato, variety, changes, grade):
    answers = {"neighbors": "none", **GOOD, **changes}
    result = grade_return(tomato, variety, answers)
    assert result.grade == grade
    assert result.findings[0].level == grade


def test_damp_seed_outranks_everything(squash, make_variety):
    variety = make_variety("SQP", "Zuke")
    result = grade_return(squash, variety, {"neighbors": "near", **GOOD, "condition": "damp"})
    assert result.grade == "R"
    assert result.title == "Not accepted"


def test_hybrid_parent(tomato, make_variety):
    hybrid = make_variety(name="Sungold", is_hybrid=True)
    result = grade_return(tomato, hybrid, {"neighbors": "none", **GOOD})
    assert result.grade == "C"
    assert result.may_be_crossed
    assert "hybrid" in result.findings[0].text


def test_no_answers_defaults_to_a(tomato, variety):
    assert grade_return(tomato, variety, {}).grade == "A"
