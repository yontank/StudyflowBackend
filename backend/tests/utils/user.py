import random
import string
from datetime import timedelta
from typing import Protocol, TypedDict, Unpack
from uuid import uuid4

import pytest
from psycopg import IntegrityError
from sqlmodel import Session, select

from app import crud
from app.core.security import create_access_token
from app.models import UserCreate, Users
from tests.utils.utils import (
    random_email,
)


def random_str():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=10))


def user_authentication_headers(
    *, email: str, session: Session
) -> dict[str, str]:

    # r = client.post(f"{settings.API_V1_STR}/login/access-token", data=data)
    user = session.exec(select(Users).where(Users.email == email)).one_or_none()

    if not user:
        raise LookupError("User not found")

    auth_token = create_access_token(user.id, timedelta(minutes=15))
    headers = {"Authorization": f"Bearer {auth_token}"}
    return headers


def create_random_user_stub(
    is_active: bool | None = None,
    is_superuser: bool | None = None,
    email: str | None = None,
) -> UserCreate:
    random_sub = str(uuid4())

    if not email:
        email = random_email()

    obj = UserCreate(google_sub=random_sub, email=email, full_name=random_str())

    if is_active is not None:
        obj.is_active = is_active

    if is_superuser is not None:
        obj.is_superuser = is_superuser

    return obj


def create_random_user(session: Session, email: str | None = None) -> Users:
    random_sub = str(uuid4())
    if not email:
        email = random_email()
    random_user = UserCreate(
        google_sub=random_sub, email=email, full_name=random_str()
    )
    if user := crud.create_user(session=session, user=random_user):
        return user
    raise IntegrityError(
        "what are the odds, created a user with existing uuid."
    )


def authentication_token_from_email(
    *, email: str, db: Session
) -> dict[str, str]:
    """
    Return a valid token for the user with given email.

    If the user doesn't exist it is created first.
    """
    user = crud.get_user_by_email(session=db, email=email)
    if not user:
        user = create_random_user(session=db, email=email)

    return user_authentication_headers(email=email, session=db)


class UserOverrides(TypedDict, total=False):
    email: str
    is_active: bool
    is_superuser: bool
    google_sub: str
    full_name: str
    picture: str


class UserCreatable(Protocol):
    def __call__(self, **overrides: Unpack[UserOverrides]) -> Users:
        """Build a random user, applying any overrides."""
        ...


@pytest.fixture
def create_user_fn(
    db: Session,
) -> UserCreatable:
    def make_user(**overrides: Unpack[UserOverrides]):
        defaults = {
            "email": random_email(),
            "full_name": random_str(),
            "is_active": True,
            "is_superuser": False,
            "picture": None,
            "google_sub": str(uuid4()),
        }
        data = {**defaults, **overrides}
        db_data = Users.model_validate(data)
        db.add(db_data)
        db.commit()
        return db_data

    return make_user


@pytest.fixture
def random_user(create_user_fn: UserCreatable):
    return create_user_fn()


@pytest.fixture
def disabled_user(create_user_fn: UserCreatable):
    return create_user_fn(is_active=False)
