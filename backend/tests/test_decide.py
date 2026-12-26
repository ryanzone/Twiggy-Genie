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


# A polite word alone must never place an order.
@pytest.mark.parametrize("text", ["please", "Please.", ", please"])
def test_please_alone_is_not_a_yes(text):
    assert not decide.is_yes(text)


# Other polite ways of agreeing still work.
@pytest.mark.parametrize("text", ["please confirm", "do it please", "confirm please", "sure"])
def test_polite_yes(text):
    assert decide.is_yes(text)


# More ways people say what they cannot eat.
@pytest.mark.parametrize("text, expected", [
    ("I have an allergy to peanuts", ["peanut"]),
    ("I can't eat peanuts", ["peanut"]),
    ("I cannot have dairy or gluten", ["dairy", "gluten"]),
    ("I don't eat dairy", ["dairy"]),
    ("I am lactose intolerant", ["dairy"]),
    ("peanuts make me sick", ["peanut"]),
    ("dairy and soy make me ill", ["dairy", "soy"]),
    ("no peanuts or dairy please", ["dairy", "peanut"]),
    ("without egg, soy and gluten", ["egg", "gluten", "soy"]),
    ("allergic to peanuts but I love prawns", ["peanut"]),
    ("allergic to peanuts and want prawns", ["peanut"]),
    ("I can't wait to eat prawns", []),
    ("I don't have time, egg roll please", []),
])
def test_more_ways_of_stating_allergens(text, expected):
    assert decide.stated_allergens(text) == expected


# Commas are part of a price; distances and times are not prices.
@pytest.mark.parametrize("text, cap", [
    ("under 1,500", 1500), ("my budget is ₹2,000", 2000), ("within 15 km", None),
    ("within 45-60 minutes", None), ("within 30 to 40 mins", None),
    ("under 300, two people", 300),
])
def test_budget_numbers(text, cap):
    assert decide.stated_budget(text) == cap


@pytest.mark.parametrize("text", [
    "suggest something", "Recommend 3 South Indian dishes", "what should I eat tonight?",
    "surprise me", "kuch sujhao", "dinner ideas under 300",
])
def test_asking_for_ideas_is_recognised(text):
    assert decide.wants_suggestions(text)


@pytest.mark.parametrize("text", ["order a masala dosa", "yes", "add one paneer biryani"])
def test_ordering_is_not_a_request_for_ideas(text):
    assert not decide.wants_suggestions(text)


def test_wanting_food_offers_choices_but_a_command_does_not():
    assert decide.wants_choices("I want egg food") and decide.wants_choices("egg fried rice please")
    assert not decide.wants_choices("order two masala dosas")
    assert not decide.wants_choices("make it two")


@pytest.mark.parametrize("text", ["I'll have the paneer biryani", "get me a dosa", "I\u2019ll take idli"])
def test_saying_you_will_have_it_is_an_order(text):
    assert not decide.wants_choices(text)


# The same limits, said in other languages.
@pytest.mark.parametrize("text, cap", [
    ("kuch teekha, ₹300 ke andar", 300), ("300 rupees ke andar", 300),
    ("₹300க்குள்", 300), ("₹300 kulla venum", 300), ("30 minute ke andar", None),
])
def test_stated_budget_in_other_languages(text, cap):
    assert decide.stated_budget(text) == cap


@pytest.mark.parametrize("text, minutes", [
    ("that arrives in 30 minutes", 30), ("within 45 mins", 45), ("under 20 min", 20),
    ("30 minute mein chahiye", 30), ("30 நிமிடங்களில்", 30), ("30 nimishathula", 30),
    ("under 300", None), ("it has been 40 minutes, where is my order", None),
])
def test_stated_minutes(text, minutes):
    assert decide.stated_minutes(text) == minutes
