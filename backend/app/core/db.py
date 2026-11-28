"""
Establish a connection to the database.

initializes it with a superuser if one
does not exist.
"""

from sqlmodel import Session, create_engine, select

from app import crud
from app.core.config import settings
from app.models import User, UserCreate

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)


# make sure all SQLModel models are imported (app.models) before initializing DB
# otherwise, SQLModel might fail to initialize relationships properly
# for more details:
# https://github.com/fastapi/full-stack-fastapi-template/issues/28


def init_db(session: Session) -> None:
    """Initialize the database with a superuser if one does not exist."""
    # Tables should be created with Alembic migrations
    # But if you don't want to use migrations, create
    # the tables un-commenting the next lines
    # from sqlmodel import SQLModel

    # This works because the models are already imported
    # and registered from app.models
    # SQLModel.metadata.create_all(engine)

    # NOTE: Decided on not creating First user through here,
    # NOTE: Using google OAuth and trying to make a superadmin through it's hard
    # NOTE: so we will just mark the super-user manually.

    # user = session.exec(
    #     select(User).where(User.email == settings.FIRST_SUPERUSER)
    # ).first()
    # if not user:
    #     user_in = UserCreate(
    #         email=settings.FIRST_SUPERUSER,
    #         is_superuser=True,
    #         full_name="Admin User",
    #     )
    #     user = crud.create_user(session=session, user_create=user_in)
