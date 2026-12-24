"""Decisions made by code, not by the model: yes or no, ask or act.

Pure functions, so each rule can be tested.
"""

import re

from app.allergens import ALIASES, normalize_allergens
from app.guardrails import TRACKED_ALLERGENS

# Patterns that mean yes.
# There must be a real "yes" word: "please" alone is not agreement.
_ACTION = r"(confirm|go ahead|place (it|the order)|order it|do it)"
_YES = re.compile(
    rf"((yes|yeah|yep|yup|confirmed|sure)([ ,]*(please|{_ACTION}))?"
    rf"|(please )?{_ACTION})( please)?")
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


# One allergy word, and a list of them: "peanuts, soy or dairy".
_ONE = rf"\b(?:{_ALLERGEN_WORD})s?\b"
_LIST = rf"{_ONE}(?:\s*(?:,|&|\band\b|\bor\b|\bnor\b)\s*(?:(?:any|no) )?{_ONE})*"
# Words that start a list of things to avoid.
_AVOID = (r"(?:\b(?:no|without|avoid)|\b(?:can't|cant|cannot|can not|don't|dont|do not|never)"
          r" (?:eat|have|take))(?: any)?")
# "allergic to ..." stops here, so "but I love prawns" is not read as an allergy.
_CLAUSE_END = r"[.;!?]|\b(?:but|though|although|however|so|love|like|want|get|order|give|find|show)\b"


# Find allergies mentioned in the message.
def stated_allergens(text: str) -> list[str]:
    """Allergens the user says to avoid: "no peanuts", "allergic to soy", "gluten free".

    When unsure it blocks more, not less.
    """
    lower = text.lower().replace("\u2019", "'")  # phones type a curly apostrophe
    phrases = re.findall(rf"{_AVOID} {_LIST}", lower)
    phrases += re.findall(rf"{_ONE}(?:[- ]free| allerg| intoleran)", lower)
    phrases += re.findall(rf"{_LIST} makes? me (?:sick|ill)\b", lower)
    # "allergic to nuts and shellfish", "an allergy to soy": read the rest of the clause.
    for rest in re.findall(r"(?:allergic|allergy|allergies|intolerant) (?:to|are|is)\b(.*)", lower):
        phrases.append(re.split(_CLAUSE_END, rest)[0])
    found = []
    for phrase in phrases:
        found += re.findall(rf"\b({_ALLERGEN_WORD})s?\b", phrase)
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
    """"under ₹1,500" -> 1500. "within 30 minutes" or "15 km" is not money."""
    match = re.search(
        r"\b(?:under|below|within|less than|max(?:imum)?|budget(?: of| is)?)\s*"
        r"(?:₹|rs\.?|inr)?\s*(\d{1,3}(?:,\d{2,3})+|\d{2,6})\b"
        # Not money if a unit follows, even after a range like "45-60".
        r"(?!(?:\s*(?:-|–|to)\s*\d+)?\s*(?:min|km|kilomet|hour|hr))", text.lower())
    return int(match[1].replace(",", "")) if match else None
