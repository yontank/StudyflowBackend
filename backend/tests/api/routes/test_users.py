import uuid

import pytest
from fastapi.testclient import TestClient
from psycopg import IntegrityError
from sqlmodel import Session, select

from app import crud
from app.core.config import settings
from app.models import Users
from tests.utils.user import (
    authentication_token_from_email,
    create_random_user,
    create_random_user_stub,
)
from tests.utils.utils import random_email


def test_get_users_superuser_me(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/me", headers=superuser_token_headers
    )
    current_user = r.json()
    assert current_user
    assert current_user["is_active"] is True
    assert current_user["is_superuser"]
    assert current_user["email"] == settings.FIRST_SUPERUSER


def test_get_users_normal_user_me(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/me", headers=normal_user_token_headers
    )
    current_user = r.json()
    assert current_user
    assert current_user["is_active"] is True
    assert current_user["is_superuser"] is False
    assert current_user["email"] == settings.EMAIL_TEST_USER


def test_get_users_me_invalid_token(client: TestClient) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert r.status_code == 403


def test_disabled_user(db: Session, client: TestClient, disabled_user: Users):
    headers = authentication_token_from_email(email=disabled_user.email, db=db)
    r = client.get(f"{settings.API_V1_STR}/users/me", headers=headers)
    assert r.status_code == 400


# def test_create_user_new_email(
#     client: TestClient, superuser_token_headers: dict[str, str], db: Session
# ) -> None:
#     with (
#         patch("app.utils.send_email", return_value=None),
#         patch("app.core.config.settings.SMTP_HOST", "smtp.example.com"),
#         patch("app.core.config.settings.SMTP_USER", "admin@example.com"),
#     ):
#         username = random_email()
#         password = random_lower_string()
#         data = {"email": username, "password": password}
#         r = client.post(
#             f"{settings.API_V1_STR}/users/",
#             headers=superuser_token_headers,
#             json=data,
#         )
#         assert 200 <= r.status_code < 300
#         created_user = r.json()
#         user = crud.get_user_by_email(session=db, email=username)
#         assert user
#         assert user.email == created_user["email"]


def test_get_existing_user_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user_in = create_random_user_stub()
    username = user_in.email

    user = crud.create_user(session=db, user=user_in)
    assert user
    r = client.get(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=superuser_token_headers,
    )
    assert 200 <= r.status_code < 300
    api_user = r.json()
    existing_user = crud.get_user_by_email(session=db, email=username)
    assert existing_user
    assert existing_user.email == api_user["email"]


def test_get_non_existing_user_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.get(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json() == {"detail": "User not found"}


# def test_get_existing_user_current_user(
#     client: TestClient, db: Session
# ) -> None:
#     user_in = create_random_user_stub()
#     user = crud.create_user(session=db, user=user_in)
#     user_id = user.id
#     username = user_in.email

#     r = client.post(
#         f"{settings.API_V1_STR}/login/access-token",
#         headers={"Authorization": f"Bearer {user.google_sub}"},
#     )
#     tokens = r.json()
#     a_token = tokens["access_token"]
#     headers = {"Authorization": f"Bearer {a_token}"}

#     r = client.get(
#         f"{settings.API_V1_STR}/users/{user_id}",
#         headers=headers,
#     )
#     assert 200 <= r.status_code < 300
#     api_user = r.json()
#     existing_user = crud.get_user_by_email(session=db, email=username)
#     assert existing_user
#     assert existing_user.email == api_user["email"]


def test_get_existing_user_permissions_error(
    db: Session,
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    user = create_random_user(db)

    r = client.get(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json() == {"detail": "The user doesn't have enough privileges"}


def test_get_non_existing_user_permissions_error(
    client: TestClient,
    normal_user_token_headers: dict[str, str],
) -> None:
    user_id = uuid.uuid4()

    r = client.get(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json() == {"detail": "The user doesn't have enough privileges"}


# def test_create_user_existing_username(
#     client: TestClient, superuser_token_headers: dict[str, str], db: Session
# ) -> None:
#     username = random_email()
#     # username = email
#     password = random_lower_string()
#     user_in = UserCreate(email=username, password=password)
#     crud.create_user(session=db, user_create=user_in)
#     data = {"email": username, "password": password}
#     r = client.post(
#         f"{settings.API_V1_STR}/users/",
#         headers=superuser_token_headers,
#         json=data,
#     )
#     created_user = r.json()
#     assert r.status_code == 400
#     assert "_id" not in created_user


# def test_create_user_by_normal_user(
#     client: TestClient, normal_user_token_headers: dict[str, str]
# ) -> None:
#     username = random_email()
#     password = random_lower_string()
#     data = {"email": username, "password": password}
#     r = client.post(
#         f"{settings.API_V1_STR}/users/",
#         headers=normal_user_token_headers,
#         json=data,
#     )
#     assert r.status_code == 403


def test_retrieve_users(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    user_in = create_random_user_stub()
    crud.create_user(session=db, user=user_in)

    user_in2 = create_random_user_stub()
    crud.create_user(session=db, user=user_in2)

    r = client.get(
        f"{settings.API_V1_STR}/users/", headers=superuser_token_headers
    )
    all_users = r.json()

    assert len(all_users["data"]) > 1
    assert "count" in all_users
    for item in all_users["data"]:
        assert "email" in item


# def test_register_user(client: TestClient, db: Session) -> None:
#     username = random_email()
#     # password = random_lower_string()
#     # full_name = random_lower_string()
#     # data = {"email": username, "password": password, "full_name": full_name}
#     # r = client.post(
#     #     f"{settings.API_V1_STR}/users/signup",
#     #     json=data,
#     # )
#     # assert r.status_code == 200

#     # created_user = r.json()
#     created_user = create_random_user(db, email=username)
#     assert created_user.email == username
#     # assert created_user["full_name"] == full_name

#     user_query = select(Users).where(Users.email == username)
#     user_db = db.exec(user_query).first()
#     assert user_db
#     assert user_db.email == username
#     assert user_db.full_name == full_name
#     verified, _ = verify_password(password, user_db.hashed_password)
#     assert verified


def test_register_user_already_exists_error(
    db: Session,
) -> None:
    with pytest.raises(IntegrityError):
        create_random_user(session=db, email=settings.FIRST_SUPERUSER)


# NOTE: Can ddo this one,need to change auth.
# def test_delete_user_me(client: TestClient, db: Session) -> None:
#     username = random_email()
#     # password = random_lower_string()
#     user = create_random_user(db, username)
#     user_id = user.id

#     login_data = {
#         "username": username,
#         "password": password,
#     }
#     r = client.post(
#         f"{settings.API_V1_STR}/login/access-token", headers={'Authorization':f'Bearer {user.google_sub}'}
#     )
#     tokens = r.json()
#     a_token = tokens["access_token"]
#     headers = {"Authorization": f"Bearer {a_token}"}

#     r = client.delete(
#         f"{settings.API_V1_STR}/users/me",
#         headers=headers,
#     )
#     assert r.status_code == 200
#     deleted_user = r.json()
#     assert deleted_user["message"] == "User deleted successfully"
#     result = db.exec(select(Users).where(Users.id == user_id)).first()
#     assert result is None

#     user_query = select(Users).where(Users.id == user_id)
#     user_db = db.execute(user_query).first()
#     assert user_db is None


def test_delete_user_me_as_superuser(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/users/me",
        headers=superuser_token_headers,
    )
    assert r.status_code == 403
    response = r.json()
    assert (
        response["detail"] == "Super users are not allowed to delete themselves"
    )


def test_delete_user_super_user(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    user = create_random_user(db, username)

    user_id = user.id
    r = client.delete(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 200
    deleted_user = r.json()
    assert deleted_user["message"] == "User deleted successfully"
    result = db.exec(select(Users).where(Users.id == user_id)).first()
    assert result is None


def test_delete_user_not_found(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    r = client.delete(
        f"{settings.API_V1_STR}/users/{uuid.uuid4()}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 404
    assert r.json()["detail"] == "User not found"


def test_delete_user_current_super_user_error(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session
) -> None:
    super_user = crud.get_user_by_email(
        session=db, email=settings.FIRST_SUPERUSER
    )
    assert super_user
    user_id = super_user.id

    r = client.delete(
        f"{settings.API_V1_STR}/users/{user_id}",
        headers=superuser_token_headers,
    )
    assert r.status_code == 403
    assert (
        r.json()["detail"] == "Super users are not allowed to delete themselves"
    )


def test_delete_user_without_privileges(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    username = random_email()
    user = create_random_user(db, username)

    r = client.delete(
        f"{settings.API_V1_STR}/users/{user.id}",
        headers=normal_user_token_headers,
    )
    assert r.status_code == 403
    assert r.json()["detail"] == "The user doesn't have enough privileges"
