from uuid import uuid4

from fastapi.testclient import TestClient
from sqlmodel import Session

from app import crud
from app.core.config import settings


def test_get_access_token_incorrect_auth_token(client: TestClient) -> None:
    google_sub = uuid4()

    r = client.post(
        f"{settings.API_V1_STR}/login/access-token",
        headers={"Authorization": f"Bearer {google_sub}"},
    )
    assert r.status_code == 400
