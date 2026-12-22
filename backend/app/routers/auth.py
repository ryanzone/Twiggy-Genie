"""Sign up, log in and the profile of the logged-in user."""

from fastapi import APIRouter, HTTPException

from app.deps import CurrentUser, SessionDep
from app.schemas.profile import (
    LoginRequest,
    ProfileResponse,
    ProfileUpdate,
    SignupRequest,
    TokenResponse,
)
from app.services import auth

router = APIRouter(prefix="/api")


@router.post("/auth/signup", status_code=201)
def signup(data: SignupRequest, session: SessionDep) -> TokenResponse:
    try:
        return TokenResponse(token=auth.signup(session, data))
    except auth.EmailTaken:
        raise HTTPException(409, "that email is already registered") from None


@router.post("/auth/login")
def login(data: LoginRequest, session: SessionDep) -> TokenResponse:
    token = auth.login(session, data.email, data.password)
    if token is None:
        raise HTTPException(401, "wrong email or password")
    return TokenResponse(token=token)


@router.get("/profile")
def get_profile(user: CurrentUser) -> ProfileResponse:
    return ProfileResponse.model_validate(user)


@router.patch("/profile")
def patch_profile(changes: ProfileUpdate, user: CurrentUser,
                  session: SessionDep) -> ProfileResponse:
    return ProfileResponse.model_validate(auth.update_profile(session, user, changes))
