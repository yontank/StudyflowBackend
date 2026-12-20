"""
Create Dependencies for the API routes.

Specifically useful utilities for dependency injection in FastAPI routes,
such as database sessions and user authentication.
"""

import uuid
from collections.abc import Generator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pydantic import ValidationError
from sqlmodel import Session

from app.core import security
from app.core.config import settings
from app.core.db import engine
from app.models import Course, TokenPayload, Users
from app.services.s3 import S3Service, get_s3_service

reusable_oauth2 = HTTPBearer(
    scheme_name="AccessToken",
    description="Access token returned by /login/access-token",
)


def get_db() -> Generator[Session]:
    """Dependency that provides a database session."""
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_db)]
TokenDep = Annotated[HTTPAuthorizationCredentials, Depends(reusable_oauth2)]
S3Dep = Annotated[S3Service, Depends(get_s3_service)]


def get_current_user(session: SessionDep, token: TokenDep) -> Users:
    """Get the current user based on the provided local token."""
    try:
        payload = jwt.decode(
            token.credentials,
            settings.SECRET_KEY,
            algorithms=[security.ALGORITHM],
        )
        token_data = TokenPayload(**payload)
    except InvalidTokenError, ValidationError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Could not validate credentials",
        )
    user = session.get(Users, token_data.sub)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return user


CurrentUser = Annotated[Users, Depends(get_current_user)]


def get_current_active_superuser(current_user: CurrentUser) -> Users:
    """Check if the current user is a superuser."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user


def get_course(session: SessionDep, course_id: uuid.UUID) -> Course:
    """Check if course exists, if not, raise 404."""
    course = session.get(Course, course_id)

    if not course:
        raise HTTPException(404, "course not found")

    return course


CourseDep = Annotated[Course, Depends(get_course)]
