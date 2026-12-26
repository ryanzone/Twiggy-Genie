"""Restaurant search and menus."""

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.allergens import normalize_allergens
from app.geo import travel_minutes
from app.guardrails import dish_block_reason, safe_name, safe_text
from app.models import Dish, Restaurant, User
from app.schemas.commerce import DishOut, Menu, MenuFilters, RestaurantSummary, SearchFilters
from app.services.errors import CommerceError


# Minutes from the restaurant to the user.
def travel_to(user: User, restaurant: Restaurant) -> int:
    return travel_minutes(restaurant.lat, restaurant.lng, user.lat, user.lng)


# Is this dish unsafe for this user?
def block_reason(user: User, dish: Dish) -> tuple[str, str] | None:
    """The guardrail verdict on one dish for one user."""
    return dish_block_reason(
        diet=user.diet, user_allergens=user.allergens, name=dish.name,
        veg_type=dish.veg_type, jain_friendly=dish.jain_friendly,
        dish_allergens=dish.allergens)


# Words people add that are not part of any dish name.
_NOT_NAMES = {"food", "foods", "dish", "dishes", "meal", "meals", "option", "options",
              "breakfast", "lunch", "dinner", "something", "light"}
# "gluten free", "dairy-free": something to leave out, not something to look for.
_FREE_FROM = re.compile(r"([a-z]+)[- ]free\b")


# Split searched words into what the dish must be and what its name must say.
def _wanted(words: str | None) -> tuple[list[str], list[str], set[str]]:
    text = (words or "").lower()
    avoid = normalize_allergens(_FREE_FROM.findall(text))
    names = _FREE_FROM.sub(" ", text).split()
    diets = {word for word in names if word in ("jain", "vegetarian")}
    return [w for w in names if w not in diets | _NOT_NAMES], avoid, diets


# Does the dish fit the searched words?
def _fits_words(dish: Dish, words: str | None) -> bool:
    """Every name word appears in the dish name ("biryanis" finds "Biryani"), and any
    diet or "... free" words are checked against the dish itself."""
    names, avoid, diets = _wanted(words)
    if "jain" in diets and not dish.jain_friendly:
        return False
    if "vegetarian" in diets and dish.veg_type != "veg":
        return False
    if avoid and dish_block_reason(diet="nonveg", user_allergens=avoid, name=dish.name,
                                   veg_type=dish.veg_type, jain_friendly=dish.jain_friendly,
                                   dish_allergens=dish.allergens):
        return False
    name = dish.name.lower()
    return all(word.removesuffix("s") in name for word in names)


# Does the dish pass the filters?
def _matches(dish: Dish, travel: int, filters: SearchFilters | MenuFilters) -> bool:
    return not (
        (filters.veg and dish.veg_type != "veg")
        or (filters.max_price is not None and dish.price > filters.max_price)
        or (filters.min_spice is not None and dish.spice_level < filters.min_spice)
        or (filters.max_eta is not None and dish.prep_minutes + travel > filters.max_eta)
    )


# Find restaurants for this user.
def search_restaurants(session: Session, user: User,
                       filters: SearchFilters) -> list[RestaurantSummary]:
    """Restaurants in the user's city: open ones first, then by rating and speed."""
    # Start with restaurants in the user's city.
    query = (select(Restaurant)
             .where(Restaurant.city == user.city)
             .options(selectinload(Restaurant.dishes)))
    if filters.cuisine:
        # "Indian" covers North and South Indian.
        query = query.where(func.lower(Restaurant.cuisine).contains(filters.cuisine.strip().lower(),
                                                               autoescape=True))
    if filters.min_rating is not None:
        query = query.where(Restaurant.rating >= filters.min_rating)
    if filters.max_price_band is not None:
        query = query.where(Restaurant.price_band <= filters.max_price_band)
    if filters.open_only:
        query = query.where(Restaurant.is_open)

    # Keep a restaurant only if at least one dish fits.
    results = []
    for restaurant in session.scalars(query):
        travel = travel_to(user, restaurant)
        # Dishes this user may not eat never count as a match.
        dishes = [d for d in restaurant.dishes
                  if _matches(d, travel, filters) and _fits_words(d, filters.dish)
                  and not block_reason(user, d)]
        if not dishes:
            continue
        results.append(RestaurantSummary(
            id=restaurant.id, city=restaurant.city,
            name=safe_name(restaurant.name, f"restaurant {restaurant.id} name"),
            description=safe_text(restaurant.description,
                                  f"restaurant {restaurant.id} description"),
            cuisine=restaurant.cuisine, rating=restaurant.rating,
            price_band=restaurant.price_band, is_open=restaurant.is_open,
            eta_minutes=travel + min(d.prep_minutes for d in dishes),
            matching_dishes=len(dishes),
        ))
    # Open first, then best rated, then fastest.
    results.sort(key=lambda r: (not r.is_open, -r.rating, r.eta_minutes, r.id))
    return results[:filters.limit]


# Show one restaurant's dishes.
def get_menu(session: Session, user: User, restaurant_id: str, filters: MenuFilters) -> Menu:
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise CommerceError("restaurant_not_found", f"no restaurant {restaurant_id}", 404)
    travel = travel_to(user, restaurant)
    dishes = session.scalars(
        select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))
    return Menu(
        restaurant_id=restaurant.id, city=restaurant.city, is_open=restaurant.is_open,
        name=safe_name(restaurant.name, f"restaurant {restaurant.id} name"),
        description=safe_text(restaurant.description,
                              f"restaurant {restaurant.id} description"),
        dishes=[
            DishOut(
                id=d.id, name=safe_name(d.name, f"dish {d.id} name"), veg_type=d.veg_type, jain_friendly=d.jain_friendly,
                spice_level=d.spice_level, allergens=d.allergens, price=d.price,
                rating=d.rating, eta_minutes=d.prep_minutes + travel,
                blocked_reason=(block_reason(user, d) or (None, None))[1],
            )
            for d in dishes if _matches(d, travel, filters)
        ],
    )
