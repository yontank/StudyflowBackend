from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from app.core.config import settings
from app.core.db import engine
from app.main import app
from app.models import Course, Users
from tests.utils.course import create_random_course_stub
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import get_superuser_token_headers


@pytest.fixture(scope="session", autouse=True)
def db() -> Generator[Session]:
    with Session(engine) as session:
        session.exec(delete(Users))
        # init_db(session)
        # generate_db_data(session)
        yield session
        session.exec(delete(Course))
        session.exec(delete(Users))
        session.commit()


@pytest.fixture(scope="module")
def client() -> Generator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def superuser_token_headers(db: Session) -> dict[str, str]:
    return get_superuser_token_headers(db)


@pytest.fixture(scope="module")
def normal_user_token_headers(db: Session) -> dict[str, str]:
    return authentication_token_from_email(
        email=settings.EMAIL_TEST_USER, db=db
    )


# Courses


@pytest.fixture()
def random_course(db: Session):
    name, prof_name, code = create_random_course_stub()

    a = Course(code=code, name=name, professor_name=prof_name)

    db.add(a)
    db.commit()
    db.refresh(a)

    return a
