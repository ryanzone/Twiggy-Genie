"""Decisions made by code, not by the model: yes or no, ask or act.

Pure functions, so each rule can be tested.
"""

import re

from app.allergens import ALIASES, normalize_allergens
from app.guardrails import TRACKED_ALLERGENS

# Patterns that mean yes.
_YES = re.compile(
    r"(yes|yeah|yep|yup|confirm(ed)?|go ahead|sure)?[ ,]*"
    r"(please|confirm|go ahead|place (it|the order)|order it|do it)?( please)?")
# Patterns that mean no.
_NO = re.compile(r"(no|nope|nah|stop|wait|not now|don'?t( place| order)?( it)?)"
                 r"( thanks| thank you| please)?")


# Small letters, no punctuation.
def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s,']", " ", text.lower()).split()).strip(" ,")


# Is the whole message a yes?
def is_yes(text: str) -> bool:
    """Only a message that is nothing but agreement. "yes but..." is not a yes."""
    plain = _plain(text)
    return bool(plain) and _YES.fullmatch(plain) is not None


# Is it a no?
def is_no(text: str) -> bool:
    return _NO.fullmatch(_plain(text)) is not None


# Words that say "I want food" without saying which.
# Words that do not say what food you want.
_FILLER = set("""a an the some any me i im i'm am is it to for of please can could you hey hi
    want need get give order send bring something anything nice good tasty great food eat
    eating meal hungry surprise whatever now today""".split())


# Too unclear to act on?
def is_vague(text: str) -> bool:
    words = _plain(text).replace(",", " ").split()
    return bool(words) and not is_yes(text) and all(w in _FILLER for w in words)


# "make it two" needs a dish chosen before.
def needs_earlier_dish(text: str) -> bool:
    """"make it two" or "swap the paneer" only make sense after a dish was chosen."""
    return re.match(r"(please )?(make (it|that|them) \w+$|swap\b|same again)",
                    _plain(text)) is not None


# Every allergy word we know.
_ALLERGEN_WORD = "|".join(sorted(
    {a.replace("_", " ") for a in TRACKED_ALLERGENS} | set(ALIASES), key=len, reverse=True))


# Find allergies mentioned in the message.
def stated_allergens(text: str) -> list[str]:
    """Allergens the user says to avoid: "no peanuts", "allergic to soy", "gluten free"."""
    lower = text.lower()
    word = rf"\b({_ALLERGEN_WORD})s?\b"
    found = re.findall(rf"\b(?:no|without|avoid) {word}", lower)
    found += re.findall(rf"{word}(?:[- ]free| allerg)", lower)
    # "allergic to nuts and shellfish": take every allergen up to the end of the clause.
    for clause in re.findall(r"allergic to ([^.;!?]+)", lower):
        found += re.findall(word, clause)
    return normalize_allergens(found)


# Diets from loosest to strictest.
_STRICTNESS = ["nonveg", "eggetarian", "veg", "jain"]
_DIET_WORDS = {"jain": "jain", "vegetarian": "veg", "veg": "veg", "eggetarian": "eggetarian"}


# Only make a diet stricter, never looser.
def stricter_diet(current: str, text: str) -> str | None:
    """A diet the user says is theirs ("I am vegetarian"), only if it is stricter.

    Loosening a safety setting from chat text is never allowed.
    """
    match = re.search(r"\bi(?: am|'m|m) (?:a |strictly |pure )?(jain|vegetarian|veg|eggetarian)\b",
                      text.lower())
    if not match:
        return None
    diet = _DIET_WORDS[match[1]]
    return diet if _STRICTNESS.index(diet) > _STRICTNESS.index(current) else None


# Find a price limit like "under 300".
def stated_budget(text: str) -> int | None:
    """"under ₹300" -> 300. "under 30 minutes" is a time, not money."""
    match = re.search(
        r"\b(?:under|below|within|less than|max(?:imum)?|budget(?: of| is)?)\s*"
        r"(?:₹|rs\.?|inr)?\s*(\d{2,6})\b(?!\s*min)", text.lower())
    return int(match[1]) if match else None
