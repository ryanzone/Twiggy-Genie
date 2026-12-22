"""Restaurant search and menus."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.geo import travel_minutes
from app.models import Dish, Restaurant, User
from app.schemas.commerce import DishOut, Menu, MenuFilters, RestaurantSummary, SearchFilters
from app.services.errors import CommerceError


def travel_to(user: User, restaurant: Restaurant) -> int:
    return travel_minutes(restaurant.lat, restaurant.lng, user.lat, user.lng)


def _matches(dish: Dish, travel: int, filters: SearchFilters | MenuFilters) -> bool:
    return not (
        (filters.veg and dish.veg_type != "veg")
        or (filters.max_price is not None and dish.price > filters.max_price)
        or (filters.min_spice is not None and dish.spice_level < filters.min_spice)
        or (filters.max_eta is not None and dish.prep_minutes + travel > filters.max_eta)
    )


def search_restaurants(session: Session, user: User,
                       filters: SearchFilters) -> list[RestaurantSummary]:
    """Restaurants in the user's city: open ones first, then by rating and speed."""
    query = (select(Restaurant)
             .where(Restaurant.city == user.city)
             .options(selectinload(Restaurant.dishes)))
    if filters.cuisine:
        query = query.where(func.lower(Restaurant.cuisine) == filters.cuisine.strip().lower())
    if filters.min_rating is not None:
        query = query.where(Restaurant.rating >= filters.min_rating)
    if filters.max_price_band is not None:
        query = query.where(Restaurant.price_band <= filters.max_price_band)
    if filters.open_only:
        query = query.where(Restaurant.is_open)

    results = []
    for restaurant in session.scalars(query):
        travel = travel_to(user, restaurant)
        dishes = [d for d in restaurant.dishes if _matches(d, travel, filters)]
        if not dishes:
            continue
        results.append(RestaurantSummary(
            id=restaurant.id, name=restaurant.name, city=restaurant.city,
            cuisine=restaurant.cuisine, rating=restaurant.rating,
            price_band=restaurant.price_band, is_open=restaurant.is_open,
            eta_minutes=travel + min(d.prep_minutes for d in dishes),
            matching_dishes=len(dishes),
        ))
    results.sort(key=lambda r: (not r.is_open, -r.rating, r.eta_minutes, r.id))
    return results[:filters.limit]


def get_menu(session: Session, user: User, restaurant_id: str, filters: MenuFilters) -> Menu:
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise CommerceError("restaurant_not_found", f"no restaurant {restaurant_id}", 404)
    travel = travel_to(user, restaurant)
    dishes = session.scalars(
        select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id))
    return Menu(
        restaurant_id=restaurant.id, name=restaurant.name, city=restaurant.city,
        is_open=restaurant.is_open,
        dishes=[
            DishOut(
                id=d.id, name=d.name, veg_type=d.veg_type, jain_friendly=d.jain_friendly,
                spice_level=d.spice_level, allergens=d.allergens, price=d.price,
                rating=d.rating, eta_minutes=d.prep_minutes + travel,
            )
            for d in dishes if _matches(d, travel, filters)
        ],
    )
