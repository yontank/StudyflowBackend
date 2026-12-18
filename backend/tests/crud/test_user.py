from fastapi.encoders import jsonable_encoder
from sqlmodel import Session

from app import crud
from app.models import Users
from tests.utils.user import create_random_user_stub
from tests.utils.utils import random_email


def test_create_user(db: Session) -> None:
    email = random_email()
    user_in = create_random_user_stub(email=email)
    user = crud.create_user(session=db, user=user_in)
    assert user
    assert user.email == email
    assert hasattr(user, "google_sub")
    assert user.google_sub is not None


# TODO: What do we do with these auth tests?
# def test_authenticate_user(db: Session) -> None:
#     email = random_email()
#     user_in = UserCreate(email=email)
#     user = create_user(session=db, email=email)
#     authenticated_user = crud.authenticate(
#         session=db, email=email, password=password
#     )
#     assert authenticated_user
#     assert user.email == authenticated_user.email


# def test_not_authenticate_user(db: Session) -> None:
#     email = random_email()
#     password = random_lower_string()
#     user = crud.authenticate(session=db, email=email, password=password)
#     assert user is None


def test_check_if_user_is_active(db: Session) -> None:
    user_in = create_random_user_stub()
    user = crud.create_user(session=db, user=user_in)
    assert user
    assert user.is_active is True


def test_check_if_user_is_active_inactive(db: Session) -> None:
    user_in = create_random_user_stub(is_active=False)
    user = crud.create_user(session=db, user=user_in)
    assert user
    assert user.is_active is False


def test_check_if_user_is_superuser(db: Session) -> None:
    user_in = create_random_user_stub(is_superuser=True)

    user = crud.create_user(session=db, user=user_in)
    assert user
    assert user.is_superuser is True


def test_check_if_user_is_superuser_normal_user(db: Session) -> None:
    user_in = create_random_user_stub()
    user = crud.create_user(session=db, user=user_in)
    assert user
    assert user.is_superuser is False


def test_get_user(db: Session) -> None:
    user_in = create_random_user_stub()
    user = crud.create_user(session=db, user=user_in)
    assert user
    user_2 = db.get(Users, user.id)
    assert user_2
    assert user.email == user_2.email
    assert jsonable_encoder(user) == jsonable_encoder(user_2)
