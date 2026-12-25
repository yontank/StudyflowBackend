from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import settings


def test_get_access_token_incorrect_auth_token(client: TestClient) -> None:
    google_sub = uuid4()

    r = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        headers={"Authorization": f"Bearer {google_sub}"},
    )
    assert r.status_code == 400


# NOTE: Cannot write tests here because we cannot mockup the google oauth done.
# TODO: See how to isolate the google authentication happening in the endpoint,
# TODO: so we can write the other tests.
# def test_check_user_not_active(user_stub: UserCreate, client: TestClient):
#     pass


# def test_create_access_token(db: Session, client: TestClient):
#     pass
