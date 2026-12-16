"""
Security utilities for the FastAPI application.

Mainly, creation, and deletion of JWT.
"""

import logging
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import HTTPException
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests
from google.oauth2 import id_token

from app.core.config import settings

logger = logging.getLogger(__name__)
ALGORITHM = "HS256"


def create_access_token(subject: str | Any, expires_delta: timedelta) -> str:
    """Create a new access token."""
    expire = datetime.now(UTC) + expires_delta
    to_encode = {"exp": expire, "sub": str(subject)}
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=ALGORITHM
    )
    return encoded_jwt


def validate_google_oauth2_token(
    token_credentials: str,
) -> Mapping[str, Any] | None:
    """
    Validate a Google OAuth2 token.

    Returns the decoded token information if valid,
    otherwise raises returns None
    """
    try:
        idinfo = id_token.verify_oauth2_token(
            token_credentials,
            requests.Request(),
            settings.GOOGLE_CLIENT_ID,
            clock_skew_in_seconds=10, #TODO: Remove later
        )
        if not idinfo.get("email_verified"):
            logger.warning("Google token rejected: email not verified")
            return None

        return idinfo
    except ValueError as e:
        logger.warning("Google token rejected: %s", e)
        return None
    except GoogleAuthError:
        logger.exception(
            "Cannot authenticate with google services, "
            "and its not a credential issue."
        )
        raise HTTPException(
            status_code=503,
        )
