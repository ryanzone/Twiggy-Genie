"""Sign up, log in and the profile of the logged-in user."""

from fastapi import APIRouter, HTTPException

from app.deps import CurrentUser, SessionDep
from app.ratelimit import LOGINS, SIGN_UPS, per_address
from app.schemas.profile import (
    LoginRequest,
    ProfileResponse,
    ProfileUpdate,
    SignupRequest,
    TokenResponse,
)
from app.services import auth

# All these web addresses start with /api.
router = APIRouter(prefix="/api")


# Create an account.
@router.post("/auth/signup", status_code=201,
             dependencies=[per_address("sign_up", SIGN_UPS)])
def signup(data: SignupRequest, session: SessionDep) -> TokenResponse:
    try:
        return TokenResponse(token=auth.signup(session, data))
    except auth.EmailTaken:
        raise HTTPException(409, "that email is already registered") from None


# Log in.
@router.post("/auth/login", dependencies=[per_address("login", LOGINS)])
def login(data: LoginRequest, session: SessionDep) -> TokenResponse:
    token = auth.login(session, data.email, data.password)
    if token is None:
        raise HTTPException(401, "wrong email or password")
    return TokenResponse(token=token)


# Show my profile.
@router.get("/profile")
def get_profile(user: CurrentUser) -> ProfileResponse:
    return ProfileResponse.model_validate(user)


# Change my profile.
@router.patch("/profile")
def patch_profile(changes: ProfileUpdate, user: CurrentUser,
                  session: SessionDep) -> ProfileResponse:
    return ProfileResponse.model_validate(auth.update_profile(session, user, changes))
