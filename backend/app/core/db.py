"""
Establish a connection to the database.

initializes it with a superuser if one
does not exist.
"""

from sqlmodel import create_engine

from app.core.config import settings

engine = create_engine(str(settings.DATABASE_URL), pool_pre_ping=True)
