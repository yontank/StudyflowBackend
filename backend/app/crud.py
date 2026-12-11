"""CRUD operations for the database, specifically for the User models."""

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.security import validate_google_oauth2_token
from app.models import UserCreate, Users


def get_user_by_email(*, session: Session, email: str) -> Users | None:
    """Return a user by email from the db."""
    statement = select(Users).where(Users.email == email)
    session_user = session.exec(statement).first()
    return session_user


def create_user(*, session: Session, user: UserCreate) -> Users | None:
    db_obj = Users.model_validate(user)
    try:
        session.add(db_obj)
        session.commit()
        session.refresh(db_obj)
        return db_obj
    except IntegrityError:
        session.rollback()
        return None


def authenticate(*, session: Session, token_credentials: str) -> Users | None:
    """
    Authenticate a Google user, creating their account on first login.

    Returning users are matched by their Google account ID (`sub`).
    Returns None if the token is invalid.
    """
    idinfo = validate_google_oauth2_token(token_credentials)

    if not idinfo or not idinfo.get("email"):
        return None

    if user := session.exec(
        select(Users).where(Users.google_sub == idinfo["sub"])
    ).first():
        return user

    user_in = UserCreate(
        email=idinfo["email"],
        full_name=idinfo.get("given_name") or idinfo["email"].split("@")[0],
        picture=idinfo.get("picture"),
        google_sub=idinfo["sub"],
        is_active=False,  # TODO: Remove later on when we are fine with adding more users to the project.
    )

    return create_user(session=session, user=user_in)
