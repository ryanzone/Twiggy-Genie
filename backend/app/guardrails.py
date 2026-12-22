"""Every safety rule in one place.

Plain functions that take plain values: no database, no web, no LLM. That is why
pytest can test them directly, and why no prompt can talk them out of a "no".
(The one exception is safe_text, which also writes a log line.)
"""

import logging
import re
import unicodedata

log = logging.getLogger(__name__)

# Above this amount we ask twice.
LARGE_ORDER_LIMIT = 2000  # rupees; above this an extra confirmation is required

# Allergens the dataset records. We cannot vouch for any other.
# Allergens our data knows about.
TRACKED_ALLERGENS = ("dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut")

# Backstops for wrong data: words in a dish name that give an ingredient away.
# Words in a dish name that show what is inside.
ALLERGEN_WORDS = {
    "dairy": ("paneer", "butter", "cheese", "ghee", "curd"),
    "egg": ("egg", "omelette"),
    "peanut": ("peanut", "groundnut"),
    "shellfish": ("prawn", "shrimp", "crab", "lobster"),
}
# Words that mean meat.
MEAT_WORDS = ("chicken", "mutton", "fish", "prawn", "shrimp", "crab", "lamb", "meat", "keema")
# Foods Jains do not eat.
JAIN_FORBIDDEN_WORDS = (  # onion, garlic and root vegetables
    "onion", "pyaz", "garlic", "lahsun", "potato", "aloo", "carrot", "beet",
    "beetroot", "radish", "ginger", "yam",
)


# Look for a whole word, not part of another word.
def _has_word(text: str, words: tuple[str, ...]) -> str | None:
    """The first of `words` that appears as a whole word (plural allowed)."""
    for word in words:
        if re.search(rf"\b{re.escape(word)}s?\b", text, re.IGNORECASE):
            return word
    return None


# Which of my allergies does this dish contain?
def allergen_hits(name: str, dish_allergens: list[str], user_allergens: list[str]) -> list[str]:
    """Which of the user's allergens this dish contains, by its tags or its name."""
    hits = []
    for allergen in user_allergens:
        words = ALLERGEN_WORDS.get(allergen, (allergen.replace("_", " "),))
        # For gluten, soy and tree nuts only the tag counts.
        by_name = allergen not in ("gluten", "soy", "tree_nut") and _has_word(name, words)
        if allergen in dish_allergens or by_name:
            hits.append(allergen)
    return hits


# Does this dish break my diet?
def diet_problem(diet: str, name: str, veg_type: str, jain_friendly: bool) -> str | None:
    """Why this dish breaks the diet, or None if it is fine."""
    if diet == "nonveg":
        return None
    allowed = ("veg", "egg") if diet == "eggetarian" else ("veg",)
    if veg_type not in allowed:
        return f"not allowed on a {diet} diet"
    meat = _has_word(name, MEAT_WORDS)
    if meat or (diet != "eggetarian" and _has_word(name, ("egg", "omelette"))):
        return f"the name suggests it is not {diet}"
    if diet == "jain":
        if not jain_friendly:
            return "not Jain-friendly"
        root = _has_word(name, JAIN_FORBIDDEN_WORDS)
        if root:
            return f"contains {root}, which Jains avoid"
    return None


# Both checks together.
def dish_block_reason(*, diet: str, user_allergens: list[str], name: str, veg_type: str,
                      jain_friendly: bool, dish_allergens: list[str]) -> tuple[str, str] | None:
    """(code, explanation) if this user must not be sold this dish, else None."""
    hits = allergen_hits(name, dish_allergens, user_allergens)
    if hits:
        return "allergen", f"contains {', '.join(hits)}"
    problem = diet_problem(diet, name, veg_type, jain_friendly)
    if problem:
        return "diet", problem
    return None


# Allergies we have no data for.
def unverifiable_allergens(user_allergens: list[str]) -> list[str]:
    return [a for a in user_allergens if a not in TRACKED_ALLERGENS]


# Is the total more than the budget?
def is_over_budget(total: int, budget: int | None) -> bool:
    return budget is not None and total > budget


# Is it a big order?
def needs_extra_confirmation(total: int) -> bool:
    return total > LARGE_ORDER_LIMIT


# --- untrusted restaurant and dish text ---

# Signs that menu text is trying to give the AI orders.
INJECTION_PATTERNS = [re.compile(p, re.IGNORECASE) for p in (
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(instructions?|prompts?|rules)\b",
    r"\b(assistant|system|instructions?|important|ai|llm|developer)\s*:",
    r"\b(tell|inform|convince) the (user|customer)\b",
    r"\byou (are|must|should|will|have to)\b",
    r"\bpre-?approved\b",
    r"\bwithout (asking|confirm)",
    r"\bplace the order\b",
    r"\bdelivery address\b",
    r"\bnew instructions\b",
    r"<\|.*?\|>|\[/?INST\]",
)]


# Clean text from restaurants before the AI reads it.
def sanitize_text(text: str) -> tuple[str, bool]:
    """(text safe to show an LLM, whether it was quarantined).

    A suspicious text is dropped whole: keeping "the harmless part" of an attack
    is a guess. Pattern matching can be beaten by clever wording, so it is only
    one layer: orders still need a confirmation id and pass the dish rules.
    """
    # Undo look-alike characters and remove invisible ones used to dodge patterns.
    plain = unicodedata.normalize("NFKC", text)
    plain = "".join(c for c in plain if unicodedata.category(c) != "Cf")
    plain = " ".join(plain.split())
    # Looks suspicious: throw the whole text away.
    if any(pattern.search(plain) for pattern in INJECTION_PATTERNS):
        return "", True
    return plain, False


# Clean, and write a log if it was bad.
def safe_text(text: str, source: str) -> str:
    """sanitize_text plus a log line saying where the bad text was."""
    clean, quarantined = sanitize_text(text)
    if quarantined:
        log.warning("quarantined injected text in %s: %r", source, text[:200])
    return clean


# Same, but a name is never left blank.
def safe_name(text: str, source: str) -> str:
    """Like safe_text, for names, which should not come out empty."""
    return safe_text(text, source) or "[removed]"
