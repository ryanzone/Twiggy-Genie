"""Turn what a person types into the allergen names the dataset uses.

A user who writes "Peanuts" must be protected from dishes tagged "peanut", so
every allergen passes through here before it is stored.
"""

# The dataset uses: dairy, egg, gluten, peanut, shellfish, soy, tree_nut.
# Other words people type, and the name our data uses.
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


# Clean up what the user typed.
def normalize_allergens(allergens: list[str]) -> list[str]:
    # A set keeps each allergen only once.
    result: set[str] = set()
    for raw in allergens:
        # Small letters, no extra spaces.
        word = " ".join(raw.lower().split())
        if word:
            # Swap in our name; unknown words stay as they are.
            result.update(ALIASES.get(word, [word]))
    return sorted(result)
