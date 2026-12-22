"""Request and response shapes for auth and profile."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.allergens import normalize_allergens
from app.geo import CITY_CENTRES

# Cities we accept, including old names.
_CITIES = {name.lower(): name for name in CITY_CENTRES} | {
    "bangalore": "Bengaluru", "bombay": "Mumbai", "new delhi": "Delhi",
    "madras": "Chennai", "poona": "Pune",
}


# Reject a city we do not deliver to.
def _known_city(value: str) -> str:
    city = _CITIES.get(value.strip().lower())
    if city is None:
        raise ValueError(f"we only deliver in: {', '.join(CITY_CENTRES)}")
    return city


# Rules for each value a user can send.
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
City = Annotated[str, AfterValidator(_known_city)]
Allergens = Annotated[
    list[Annotated[str, StringConstraints(max_length=40)]],
    Field(max_length=20),
    AfterValidator(normalize_allergens),
]
Budget = Annotated[int, Field(gt=0, le=1_000_000)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Email = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, max_length=254,
    pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


# What we know about a user. Also the body of /api/eval/token.
class ProfileFields(BaseModel):
    """What a user tells us about how they eat and where they are."""

    diet: Diet
    allergens: Allergens = []
    city: City
    budget: Budget | None = None


# Extra things needed to create an account.
class SignupRequest(ProfileFields):
    email: Email
    password: Password
    address: Address | None = None


# What login needs.
class LoginRequest(BaseModel):
    email: Email
    password: Annotated[str, Field(max_length=128)]


# Changing a profile. Every field is optional.
class ProfileUpdate(BaseModel):
    """PATCH: only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid")  # a typo must not be silently ignored

    diet: Diet | None = None
    allergens: Allergens | None = None
    city: City | None = None
    address: Address | None = None
    lat: Annotated[float, Field(ge=-90, le=90)] | None = None
    lng: Annotated[float, Field(ge=-180, le=180)] | None = None
    budget: Budget | None = None  # null removes the budget

    # Some fields may be left out, but not set to empty.
    @field_validator("diet", "allergens", "city", "address", "lat", "lng", mode="before")
    @classmethod
    def not_null(cls, value):
        # Validators run only for fields that were sent, so None here is explicit.
        if value is None:
            raise ValueError("cannot be null")
        return value


# The reply holding the login key.
class TokenResponse(BaseModel):
    token: str


# What we show about a user. No password here.
class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # can be built from a User row

    id: int
    email: str | None
    diet: Diet
    allergens: list[str]
    city: str
    address: str
    lat: float
    lng: float
    budget: int | None
