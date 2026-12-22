import pytest

from app.agent import decide


# These count as yes.
@pytest.mark.parametrize("text", [
    "yes", "Yes!", "yes please", "yeah", "confirm", "Yes, place it.", "place the order",
    "go ahead", "yes go ahead",
])
def test_explicit_yes(text):
    assert decide.is_yes(text)


# These do not.
@pytest.mark.parametrize("text", [
    "yes but make it two", "ok", "maybe", "no", "not yet", "is it spicy? yes or no",
    "don't place it", "yesterday's order", "",
])
def test_not_a_yes(text):
    assert not decide.is_yes(text)


def test_no():
    assert decide.is_no("No thanks.") and decide.is_no("don't place it")
    assert not decide.is_no("no peanuts please")


# Unclear requests.
@pytest.mark.parametrize("text", [
    "something nice", "I'm hungry", "order me some food", "surprise me", "get me something good",
])
def test_vague(text):
    assert decide.is_vague(text)


@pytest.mark.parametrize("text", [
    "something spicy", "paneer", "dinner under 300", "order from Spice House 7", "yes",
])
def test_not_vague(text):
    assert not decide.is_vague(text)


@pytest.mark.parametrize("text, expected", [
    ("make it two", True), ("make that 3", True), ("swap the paneer for something mild", True),
    ("chicken biryani for two", False),
])
def test_needs_an_earlier_dish(text, expected):
    assert decide.needs_earlier_dish(text) is expected


# Allergies found in a message.
@pytest.mark.parametrize("text, expected", [
    ("order something spicy, no peanuts, I am vegetarian", ["peanut"]),
    ("a vegetarian dinner without dairy under 350", ["dairy"]),
    ("chinese food, I am allergic to soy", ["soy"]),
    ("I'm allergic to nuts and shellfish", ["peanut", "shellfish", "tree_nut"]),
    ("jain food, gluten free", ["gluten"]),
    ("egg fried rice please", []),
    ("no rush, no problem", []),
])
def test_stated_allergens(text, expected):
    assert decide.stated_allergens(text) == expected


# Diet only gets stricter.
@pytest.mark.parametrize("current, text, expected", [
    ("nonveg", "I am vegetarian", "veg"),
    ("veg", "I'm jain", "jain"),
    ("jain", "I am vegetarian", None),             # never loosens
    ("nonveg", "a vegetarian dinner", None),       # one meal is not a lifestyle
    ("veg", "I am not vegetarian", None),
])
def test_stated_diet(current, text, expected):
    assert decide.stricter_diet(current, text) == expected


# Price limits are read.
@pytest.mark.parametrize("text, cap", [
    ("under ₹300 that arrives in 30 minutes", 300), ("dessert under 150", 150),
    ("below rs. 500", 500), ("arrives in under 30 minutes", None), ("table for 2", None),
])
def test_stated_budget(text, cap):
    assert decide.stated_budget(text) == cap
