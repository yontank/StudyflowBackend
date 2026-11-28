"""CRUD operations for the database, specfically for the User models."""

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.security import validate_google_oauth2_token
from app.models import User, UserCreate


def create_user(*, session: Session, user_create: UserCreate) -> User:
    """Create a new user using Google OAuth2 credentials."""
    db_obj = User.model_validate(user_create)
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def get_user_by_email(*, session: Session, email: str) -> User | None:
    """Return a user by email from the db."""
    statement = select(User).where(User.email == email)
    session_user = session.exec(statement).first()
    return session_user


def authenticate(*, session: Session, token_credentials: str) -> User | None:
    """
    Authenticate a Google user, creating their account on first login.

    Returning users are matched by their Google account ID (`sub`).
    Returns None if the token is invalid.
    """
    idinfo = validate_google_oauth2_token(token_credentials)

    if not idinfo or not idinfo.get("email"):
        return None

    if user := session.exec(
        select(User).where(User.google_sub == idinfo["sub"])
    ).first():
        return user

    # First login: create the account from the verified token only
    user = User(
        email=idinfo["email"],
        full_name=idinfo.get("given_name") or idinfo["email"].split("@")[0],
        picture=idinfo.get("picture"),
        google_sub=idinfo["sub"],
    )

    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return None

    session.refresh(user)
    return user
