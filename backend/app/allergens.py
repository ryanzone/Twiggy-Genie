"""Turn what a person types into the allergen names the dataset uses.

A user who writes "Peanuts" must be protected from dishes tagged "peanut", so
every allergen passes through here before it is stored.
"""

# The dataset uses: dairy, egg, gluten, peanut, shellfish, soy, tree_nut.
ALIASES: dict[str, list[str]] = {
    "milk": ["dairy"], "lactose": ["dairy"],
    "eggs": ["egg"],
    "wheat": ["gluten"],
    "peanuts": ["peanut"], "groundnut": ["peanut"], "groundnuts": ["peanut"],
    "prawn": ["shellfish"], "prawns": ["shellfish"], "shrimp": ["shellfish"],
    "soya": ["soy"],
    "tree nut": ["tree_nut"], "tree nuts": ["tree_nut"], "tree_nuts": ["tree_nut"],
    # "nuts" is ambiguous, so block both kinds.
    "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"],
}


def normalize_allergens(allergens: list[str]) -> list[str]:
    result: set[str] = set()
    for raw in allergens:
        word = " ".join(raw.lower().split())
        if word:
            result.update(ALIASES.get(word, [word]))
    return sorted(result)
