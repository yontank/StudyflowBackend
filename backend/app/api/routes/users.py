"""API endpoint for users login and management."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import col, func, select

from app.api.deps import (
    CurrentUser,
    SessionDep,
    get_current_active_superuser,
)
from app.models import (
    Message,
    UserPublic,
    Users,
    UsersPublic,
)
from app.services.ratelimiter import DEFAULT_TIME, limiter

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/",
    dependencies=[Depends(get_current_active_superuser)],
    response_model=UsersPublic,
)
@limiter.limit(limit_value=DEFAULT_TIME)
def read_users(
    request: Request, session: SessionDep, skip: int = 0, limit: int = 100
) -> Any:
    """Retrieve users."""
    count_statement = select(func.count()).select_from(Users)
    count = session.exec(count_statement).one()

    statement = (
        select(Users)
        .order_by(col(Users.created_at).desc())
        .offset(skip)
        .limit(limit)
    )
    users = session.exec(statement).all()

    users_public = [UserPublic.model_validate(user) for user in users]
    return UsersPublic(data=users_public, count=count)


@router.get("/me", response_model=UserPublic)
@limiter.limit(limit_value=DEFAULT_TIME)
def read_user_me(request: Request, current_user: CurrentUser) -> Any:
    """Get current logged user."""
    return current_user


@router.delete("/me", response_model=Message)
@limiter.limit(limit_value=DEFAULT_TIME)
def delete_user_me(
    request: Request, session: SessionDep, current_user: CurrentUser
) -> Any:
    """
    Delete own user.

    Deletes current logged user, fails on superuser.
    """
    if current_user.is_superuser:
        raise HTTPException(
            status_code=403,
            detail="Super users are not allowed to delete themselves",
        )
    session.delete(current_user)
    session.commit()
    return Message(message="User deleted successfully")


@router.get("/{user_id}", response_model=UserPublic)
@limiter.limit(limit_value=DEFAULT_TIME)
def read_user_by_id(
    request: Request,
    user_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUser,
) -> Any:
    """Get a specific user by id."""
    user = session.get(Users, user_id)
    if user == current_user:
        return user
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403,
            detail="The user doesn't have enough privileges",
        )
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.delete(
    "/{user_id}", dependencies=[Depends(get_current_active_superuser)]
)
@limiter.limit(limit_value=DEFAULT_TIME)
def delete_user(
    request: Request,
    session: SessionDep,
    current_user: CurrentUser,
    user_id: uuid.UUID,
) -> Message:
    """Delete a user."""
    user = session.get(Users, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user == current_user:
        raise HTTPException(
            status_code=403,
            detail="Super users are not allowed to delete themselves",
        )
    session.delete(user)
    session.commit()
    return Message(message="User deleted successfully")
