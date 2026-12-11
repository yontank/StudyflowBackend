"""Contains utility routes for the FastAPI application."""

from fastapi import APIRouter, Depends, Request
from pydantic.networks import EmailStr

from app.api.deps import get_current_active_superuser
from app.models import Message
from app.services.ratelimiter import DEFAULT_TIME, limiter
from app.utils import generate_test_email, send_email

router = APIRouter(prefix="/utils", tags=["utils"])


@router.get("/health-check/")
@limiter.limit(limit_value=DEFAULT_TIME)
async def health_check(request: Request) -> bool:
    """Health check endpoint."""
    return True
