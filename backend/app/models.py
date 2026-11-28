"""Create Models for Endpoints Return Types."""

import uuid
from datetime import UTC, datetime

from pydantic import EmailStr
from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def get_datetime_utc() -> datetime:
    """Return the current datetime, timezoned UTC."""
    return datetime.now(UTC)


# Shared properties
class UserBase(SQLModel):
    """Main Properties of User Model."""

    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str = Field(max_length=255)
    picture: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    """
    Model For User Creation.

    Used internally only, after a user was verified.
    """


# TODO: We need to register later on.
# class UserRegister(SQLModel):
#     email: EmailStr = Field(max_length=255)
#     picture: HttpUrl | None = Field(default=None, max_length=255)
#     full_name: str | None = Field(default=None, max_length=255)


class User(UserBase, table=True):
    """User Table in the DB."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(
        default_factory=get_datetime_utc,
        sa_type=DateTime(timezone=True),  # type: ignore
    )
    google_sub: str = Field(unique=True, max_length=255)


# Properties to return via API, id is always required
class UserPublic(UserBase):
    """Return model for a single user via Restful API."""

    id: uuid.UUID
    created_at: datetime | None = None


class UsersPublic(SQLModel):
    """Return A List of users via restful API."""

    data: list[UserPublic]
    count: int


# Generic message
class Message(SQLModel):
    """Return message for empty restful APIs."""

    message: str


# JSON payload containing access token
class Token(SQLModel):
    """JSON Payload containing access token."""

    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    """Simple Contents of JWT token."""

    sub: str | None = None
