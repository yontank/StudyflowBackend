import random
import string
from datetime import timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from app.core.security import create_access_token
from app.models import Users


def random_digit_numbers(n: int):
    return "".join(["{}".format(random.randint(0, 9)) for num in range(0, n)])


def random_lower_string() -> str:
    return "".join(random.choices(string.ascii_lowercase, k=32))


def random_email() -> str:
    return f"{random_lower_string()}@{random_lower_string()}.com"


def get_superuser_token_headers(session: Session) -> dict[str, str]:
    admin_id = "a11ce000-0000-4000-8000-000000000000"

    admin = session.get(Users, admin_id)

    if not admin:
        alice = Users(
            id=UUID(admin_id),
            email=settings.FIRST_SUPERUSER,
            full_name="Alice Alison",
            picture="http://example.com",
            google_sub="a11ce000-0000-4000-8000-000000000000",
            is_superuser=True,
        )
        session.add(alice)
        session.commit()

    a_token = create_access_token(admin_id, timedelta(minutes=5))

    headers = {"Authorization": f"Bearer {a_token}"}
    return headers
