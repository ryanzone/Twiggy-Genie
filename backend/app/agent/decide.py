"""Decisions made by code, not by the model: yes or no, ask or act.

Pure functions, so each rule can be tested.
"""

import re
import unicodedata

from app.allergens import ALIASES, normalize_allergens
from app.guardrails import TRACKED_ALLERGENS

# Patterns that mean yes.
# There must be a real "yes" word: "please" alone is not agreement.
_ACTION = r"(confirm|go ahead|place (it|the order)|order it|do it|order kar ?do)"
# Yes in Hinglish, Tamil, Kannada, Telugu and Marathi, typed or spoken.
_LOCAL_YES = (r"haan|haan ji|ji haan|aama|aamaa|haudu|avunu|hoy|"
              r"हाँ|हां|जी हाँ|जी हां|होय|ஆம்|ஆமா|ಹೌದು|అవును")
_YES = re.compile(
    rf"((yes|yeah|yep|yup|confirmed|sure|{_LOCAL_YES})([ ,]*(please|{_ACTION}))?"
    rf"|(please )?{_ACTION})( please)?")
# Patterns that mean no.
_LOCAL_NO = (r"nahi|nahin|nahi chahiye|vendam|venda|beda|vaddu|nako|"
             r"नहीं|नही|नको|வேண்டாம்|ಬೇಡ|వద్దు")
_NO = re.compile(rf"(no|nope|nah|stop|wait|not now|don'?t( place| order)?( it)?|{_LOCAL_NO})"
                 r"( thanks| thank you| please)?")


# Small letters, no punctuation.
def _plain(text: str) -> str:
    # Drop punctuation and symbols only: Indian scripts need their vowel marks.
    kept = "".join(c if c in ",'" or unicodedata.category(c)[0] not in "PS" else " "
                   for c in text.lower())
    return " ".join(kept.split()).strip(" ,")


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


# Asking for ideas, in English or an Indian language, typed or spoken.
_SUGGEST = re.compile(
    r"\b(?:suggest\w*|sujh?est\w*|recommend\w*|options|ideas|surprise me|sujh?ao|sujhav)\b|"
    r"\bwhat (?:should|can|shall|do) (?:i|we) (?:eat|order|have|get|try)\b|"
    r"सुझा|பரிந்துரை|ಸಲಹೆ|సూచన")


# "Suggest something" wants choices, not an order.
def wants_suggestions(text: str) -> bool:
    return _SUGGEST.search(text.lower()) is not None


# Words of a clear command, or one that points at something already chosen.
_COMMAND = re.compile(
    r"\b(?:i'll have|i will have|i'll take|i will take|get me|book|buy|"
    r"order|add|make|swap|place|remove|cancel|track|change|cart|same|that|this|it|one|"
    r"first|second|third|preview|choose|pick|two|three|four|five|six|ten)\b")


# "I want egg food" should offer a choice; "order two dosas" should just do it.
def wants_choices(text: str) -> bool:
    return wants_suggestions(text) or _COMMAND.search(text.lower().replace("\u2019", "'")) is None


# "Order my usual": repeat a past order.
def wants_usual(text: str) -> bool:
    return re.search(r"\b(?:my usual|the usual|reorder|order again|same as last time)\b",
                     text.lower()) is not None


# "When is it coming?" in the ways people ask it.
_STATUS = re.compile(
    r"\bwhen (?:is|will|does) (?:it|my (?:order|food))\b|"
    r"\bwhere(?:'s| is)? (?:it|my (?:order|food)|the (?:order|food))\b|"
    r"\bhow (?:much )?long (?:more|until|till|left|for my)\b|"
    r"\b(?:order status|status of my order|track (?:it|my order|the order))\b|"
    r"\bis (?:it|my (?:order|food)) (?:coming|on the way|here)\b|"
    r"\b(?:kab aayega|kab aaega|kitni der)\b")


def asks_order_status(text: str) -> bool:
    return _STATUS.search(text.lower().replace("\u2019", "'")) is not None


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


# Food names in other languages, and the English word we use for each.
_LOCAL_FOODS = {
    "peanut": "mungfali moongphali मूंगफली शेंगदाणे வேர்க்கடலை ಕಡಲೆಕಾಯಿ వేరుశెనగ",
    "dairy": "doodh दूध பால் ಹಾಲು పాలు",
    "egg": "anda अंडा अंडे अंडी முட்டை ಮೊಟ್ಟೆ గుడ్డు",
    "gluten": "gehun गेहूं गहू கோதுமை ಗೋಧಿ గోధుమ",
}
# Words that mean "avoid" or "allergy" in those languages.
_LOCAL_AVOID = re.compile(
    r"allerg|\b(?:nahi|nahin|mat|bina|vendam|venda|beda|vaddu|nako)\b|"
    r"एलर्जी|अ‍ॅलर्जी|ऍलर्जी|नहीं|नही|बिना|मत|नको|அலர்ஜி|ஒவ்வாமை|வேண்டாம்|ಅಲರ್ಜಿ|ಬೇಡ|అలెర్జీ|వద్దు")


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
    # "peanut se allergy", "peanuts nahi", "peanut vendam", "bina peanut".
    phrases += re.findall(rf"{_LIST} (?:se |ki )?(?:allerg|nahi|nahin|mat\b|vendam|venda|beda|vaddu|nako)",
                          lower)
    phrases += re.findall(rf"\bbina {_LIST}", lower)
    if _LOCAL_AVOID.search(lower):
        phrases += [english for english, names in _LOCAL_FOODS.items()
                    if any(name in lower for name in names.split())]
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
    if not match:  # Hindi and Tamil put the words after the number: "300 ke andar"
        match = re.search(
            r"(\d{1,3}(?:,\d{2,3})+|\d{2,6})\s*(?:rupees?\s*|rs\.?\s*|ரூபாய்)?"
            r"(?:ke andar|से कम|के अंदर|se kam|க்குள்|kulla\b)", text.lower())
    return int(match[1].replace(",", "")) if match else None


# Find a time limit like "in 30 minutes".
def stated_minutes(text: str) -> int | None:
    """The longest wait asked for. "It has been 40 minutes" is not a limit."""
    lower = text.lower()
    match = (re.search(r"\b(?:in|within|under|less than)\s+(\d{1,3})\s*min", lower)
             or re.search(r"(\d{1,3})\s*(?:(?:minutes?|mins?|मिनट)\s*(?:mein\b|me\b|ke andar|में|के अंदर)"
                          r"|நிமிட|nimish)", lower))
    return int(match[1]) if match else None
