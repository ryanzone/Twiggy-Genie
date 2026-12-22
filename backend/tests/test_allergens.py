import pytest

from app.allergens import normalize_allergens


# Typed allergy words are cleaned correctly.
@pytest.mark.parametrize("given, stored", [
    (["Peanuts", " peanut "], ["peanut"]),
    (["nuts"], ["peanut", "tree_nut"]),
    (["Tree Nuts"], ["tree_nut"]),
    (["milk", "lactose"], ["dairy"]),
    (["wheat", "prawns", "eggs", "soya"], ["egg", "gluten", "shellfish", "soy"]),
    (["sesame"], ["sesame"]),  # unknown ones are kept, never dropped
    (["", "  "], []),
])
def test_normalize_allergens(given, stored):
    assert normalize_allergens(given) == stored
