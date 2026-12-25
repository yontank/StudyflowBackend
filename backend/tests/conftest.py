from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import URL, make_url
from sqlmodel import Session, SQLModel, create_engine, text

from app.api.deps import get_db
from app.core.config import settings
from app.main import app
from tests.utils.user import authentication_token_from_email
from tests.utils.utils import get_superuser_token_headers

pytest_plugins = [
    "tests.utils.course",
    "tests.utils.exam",
    "tests.utils.major",
    "tests.utils.minor",
    "tests.utils.question",
    "tests.utils.user",
]


def _create_test_db(db_url: URL):
    # CREATE DATABASE can't run in a transaction or from the database itself
    admin_engine = create_engine(
        db_url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    with admin_engine.connect() as conn:
        conn.execute(text("DROP DATABASE IF EXISTS app_test WITH (FORCE)"))
        conn.execute(text("CREATE DATABASE app_test"))
    admin_engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def db() -> Generator[Session]:
    db_url = make_url(str(settings.DATABASE_URL))
    db_url = db_url.set(database="app_test")

    _create_test_db(db_url)

    engine = create_engine(db_url, pool_pre_ping=True)

    def get_test_db() -> Generator[Session]:
        with Session(engine) as session:
            yield session

    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_db] = get_test_db

    with Session(engine) as session:
        yield session
        session.commit()

    SQLModel.metadata.drop_all(engine)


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
