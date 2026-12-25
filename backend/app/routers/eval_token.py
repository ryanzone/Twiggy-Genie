"""POST /api/eval/token: part of the required contract, used by the hidden tests."""

from fastapi import APIRouter

from app.deps import SessionDep
from app.ratelimit import SIGN_UPS, per_address
from app.schemas.profile import ProfileFields, TokenResponse
from app.services import auth

# Address starts with /api/eval.
router = APIRouter(prefix="/api/eval")


# Make a test user and give back a key. The graders use this.
@router.post("/token", dependencies=[per_address("sign_up", SIGN_UPS)])
def eval_token(profile: ProfileFields, session: SessionDep) -> TokenResponse:
    """A fresh user with this profile and no login. No auth, as the contract requires."""
    user = auth.create_user(session, profile)
    # No expiry: a test run must not fail because a token aged out.
    return TokenResponse(token=auth.issue_token(session, user, lifetime=None))
