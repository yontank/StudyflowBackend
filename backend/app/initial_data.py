"""
Initialize the database with initial data.

Starts logger and initializes the database with a superuser if one does not exist.
"""

import logging

from sqlmodel import Session

from app.core.db import engine, init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init() -> None:
    """Initialize the database."""
    with Session(engine) as session:
        init_db(session)


def main() -> None:
    """Initialize the database and log the process."""
    logger.info("Creating initial data")
    init()
    logger.info("Initial data created")


if __name__ == "__main__":
    main()
