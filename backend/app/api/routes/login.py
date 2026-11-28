"""Login route for the API."""

from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import crud
from app.api.deps import CurrentUser, SessionDep
from app.core import security
from app.core.config import settings
from app.models import Token, UserPublic

router = APIRouter(tags=["login"])

google_id_token = HTTPBearer(
    scheme_name="GoogleIdToken",
    description="Google ID token from Google Sign-In",
)
GoogleTokenDep = Annotated[
    HTTPAuthorizationCredentials, Depends(google_id_token)
]


@router.post("/login/access-token")
def login_access_token(
    session: SessionDep,
    google_token: GoogleTokenDep,
) -> Token:
    """Exchange a Google ID token for an app access token.

    Get an access token for future requests.
    """
    user = crud.authenticate(
        session=session, token_credentials=google_token.credentials
    )
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect email")
    elif not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    access_token_expires = timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return Token(
        access_token=security.create_access_token(
            user.id, expires_delta=access_token_expires
        )
    )


@router.post("/login/test-token", response_model=UserPublic)
def test_token(current_user: CurrentUser) -> Any:
    """Test access token."""
    return current_user
